# invite-user.ps1
# Lets one person open the hosted page. Someone who isn't in the tenant yet is invited as a guest, by email.
# Then they are assigned to the app. It is safe to run again. The address is not stored in the repository.
#
# Run after `azd up`, in PowerShell from the repository folder:
#   powershell -ExecutionPolicy Bypass -File .\scripts\invite-user.ps1 -Email someone@example.com

param([Parameter(Mandatory)][string]$Email)

$ErrorActionPreference = 'Stop'

# Names and addresses saved by `azd up` in .azure/ (never committed).
$azd = azd env get-values --output json | ConvertFrom-Json
if (-not $azd.SIGN_IN_CLIENT_ID) { throw 'Sign-in is not set up in this folder yet. Run: azd up' }

# Microsoft Graph, in the project's own tenant, with your az sign-in.
$token = az account get-access-token --tenant $azd.AZURE_TENANT_ID --resource-type ms-graph --query accessToken --output tsv
if ($LASTEXITCODE -ne 0) { throw 'Sign in to the project tenant first: az login --tenant <tenant>' }

function Invoke-Graph($method, $path, $body) {
    $request = @{ Method = $method; Uri = "https://graph.microsoft.com/v1.0/$path"; Headers = @{ Authorization = "Bearer $token" } }
    if ($body) {
        $request.Body = $body | ConvertTo-Json
        $request.ContentType = 'application/json'
    }
    Invoke-RestMethod @request
}

$app = Invoke-Graph Get "servicePrincipals(appId='$($azd.SIGN_IN_CLIENT_ID)')?`$select=id"

$address = [Uri]::EscapeDataString($Email.Replace("'", "''"))
$users = @((Invoke-Graph Get "users?`$filter=mail eq '$address' or userPrincipalName eq '$address'&`$select=id").value)
if ($users.Count -gt 1) { throw "More than one account in the tenant uses $Email." }

if ($users.Count -eq 1) {
    $userId = $users[0].id
    Write-Output 'Already in the tenant, so no invitation was sent.'
} else {
    $invitation = Invoke-Graph Post 'invitations' @{
        invitedUserEmailAddress = $Email
        inviteRedirectUrl       = $azd.WEB_APP_URL
        sendInvitationMessage   = $true
    }
    $userId = $invitation.invitedUser.id
    Write-Output 'Invited as a guest. The invitation email may land in junk mail or not arrive: send them the address too.'
}

$assigned = @((Invoke-Graph Get "users/$userId/appRoleAssignments?`$filter=resourceId eq $($app.id)").value)
if ($assigned.Count) {
    Write-Output 'Already assigned to the app.'
} else {
    # The all-zero role is the default access role of an app that defines no roles of its own.
    Invoke-Graph Post "servicePrincipals/$($app.id)/appRoleAssignedTo" @{
        principalId = $userId
        resourceId  = $app.id
        appRoleId   = '00000000-0000-0000-0000-000000000000'
    } | Out-Null
    Write-Output 'Assigned to the app.'
}
Write-Output "They can sign in at $($azd.WEB_APP_URL)"
