# check-azure.ps1
# Checks the Azure setup. It creates nothing in Azure.
#   1. Key sign-in is turned off on the Foundry resource.
#   2. The budget and its email alerts exist.
#   3. A visitor who isn't signed in is sent to Microsoft sign-in, not shown the page.
#   4. Only people assigned to the app get in.
#   5. Sign-in works without a client secret.
#   6. The model replies to a call from this computer, without a key.
#   7. The model replies to a call from inside the web app, without a key.
#   8. The app on the web app shows the screens only to signed-in visitors, and refuses local mode there.
#   9. The database is serverless and its key sign-in is turned off.
#  10. The claims system and the working store pass the store checks from this computer and from the web app,
#      without a key. The same checks run in memory in scripts\check.ps1. They remove what they write.
#  11. The evidence agent fills a sample claim's checklist from inside the web app, without a key (about $0.001).
#  12. When the keep-awake test is turned on, it visits the web app every 5 minutes and expects the sign-in redirect.
#
# Run after `azd up`, in PowerShell from the repository folder:
#   powershell -ExecutionPolicy Bypass -File .\scripts\check-azure.ps1
# If a check fails just after a setup run, the web app may still be restarting: wait 5 minutes and run it again.

$ErrorActionPreference = 'Stop'
$script:failed = 0

# Names and addresses saved by `azd up` in .azure/ (never committed).
$azd = azd env get-values --output json | ConvertFrom-Json
$sub = $azd.AZURE_SUBSCRIPTION_ID
$rg = $azd.AZURE_RESOURCE_GROUP
if (-not $sub -or -not $rg) { throw 'Azure is not set up in this folder yet. Run: azd up' }

function Invoke-Az {
    $output = az @args --subscription $sub
    if ($LASTEXITCODE -ne 0) { throw "az $($args[0]) $($args[1]) failed" }
    $output
}

# Runs one of the scripts in this folder inside the web app. It prints "OK ..." or "ERROR ...".
function Invoke-InWebApp($script) {
    $code = Get-Content -Raw -Path (Join-Path $PSScriptRoot $script)
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($code))
    $file = "claimsurge-check-$(Get-Date -Format 'yyyyMMddHHmmss').txt"

    # `az webapp exec` only starts the command, so the script writes its answer to a file that is read back.
    Invoke-Az webapp exec --resource-group $rg --name $azd.WEB_APP_NAME --mode execute --shell /bin/sh `
        --shell-command "echo $encoded | base64 -d > /tmp/claimsurge-check.py && python3 /tmp/claimsurge-check.py > /home/LogFiles/$file 2>&1" --only-show-errors | Out-Null

    $hosts = Invoke-Az webapp show --resource-group $rg --name $azd.WEB_APP_NAME --query enabledHostNames --output tsv
    $scm = $hosts | Where-Object { $_ -like '*.scm.*' } | Select-Object -First 1
    $token = Invoke-Az account get-access-token --query accessToken --output tsv
    $result = ''
    for ($i = 0; $i -lt 30 -and $result -notmatch '^(OK|ERROR)'; $i++) {
        Start-Sleep -Seconds 4
        try {
            $result = "$(Invoke-RestMethod -Uri "https://$scm/api/vfs/LogFiles/$file" -Headers @{ Authorization = "Bearer $token" })"
        } catch { }
    }
    if ($result -notmatch '^OK') { throw $(if ($result) { $result.Trim() } else { 'no reply from inside the web app' }) }
    $result.Trim().Substring(3)
}

function Check($name, [scriptblock]$test) {
    try {
        Write-Output "PASS  $name - $(& $test)"
    } catch {
        $script:failed++
        Write-Output "FAIL  $name - $($_.Exception.Message)"
    }
}

Check 'Key sign-in is turned off' {
    $off = Invoke-Az cognitiveservices account show --resource-group $rg --name $azd.FOUNDRY_ACCOUNT_NAME --query properties.disableLocalAuth --output tsv
    if ($off -ne 'true') { throw "disableLocalAuth is '$off'" }
    'only Microsoft Entra sign-in works'
}

Check 'Budget with email alerts' {
    $url = "https://management.azure.com/subscriptions/$sub/resourceGroups/$rg/providers/Microsoft.Consumption/budgets/budget-claimsurge?api-version=2023-11-01"
    $budget = Invoke-Az rest --method get --url $url | ConvertFrom-Json
    $alerts = @($budget.properties.notifications.PSObject.Properties)
    if ($alerts.Count -eq 0) { throw 'the budget has no alerts' }
    "$([int]$budget.properties.amount) USD a month, $($alerts.Count) email alerts"
}

Check 'Visitors must sign in' {
    # Redirects are followed by hand, to see where a visitor who isn't signed in really ends up.
    Add-Type -AssemblyName System.Net.Http
    $handler = [Net.Http.HttpClientHandler]@{ AllowAutoRedirect = $false }
    $client = [Net.Http.HttpClient]::new($handler)
    $client.Timeout = [TimeSpan]::FromSeconds(240)
    $client.DefaultRequestHeaders.UserAgent.ParseAdd('Mozilla/5.0')

    $url = [Uri]$azd.WEB_APP_URL
    $appHost = $url.Host
    for ($hop = 0; $hop -lt 3 -and $url.Host -eq $appHost; $hop++) {
        $response = $client.GetAsync($url).GetAwaiter().GetResult()
        if ([int]$response.StatusCode -ne 302) { throw "HTTP $([int]$response.StatusCode) from $url, expected a redirect to sign-in" }
        $url = [Uri]::new($url, $response.Headers.Location)
    }
    if ($url.Host -notin 'login.microsoftonline.com', 'login.windows.net') { throw "sent to $($url.Host), not Microsoft sign-in" }
    if ($url.AbsolutePath -notlike "/$($azd.AZURE_TENANT_ID)/*") { throw 'sent to the sign-in of another tenant' }
    if ($url.Query -notmatch "client_id=$($azd.SIGN_IN_CLIENT_ID)") { throw 'sent to sign-in for another app' }
    "redirected to $($url.Host) for this tenant and this app"
}

# Microsoft Graph, to read the app's sign-in settings.
function Get-Graph($path) {
    $token = Invoke-Az account get-access-token --resource-type ms-graph --query accessToken --output tsv
    Invoke-RestMethod -Headers @{ Authorization = "Bearer $token" } -Uri "https://graph.microsoft.com/v1.0/$path"
}

Check 'Only assigned people get in' {
    $app = Get-Graph "servicePrincipals(appId='$($azd.SIGN_IN_CLIENT_ID)')?`$select=id,appRoleAssignmentRequired"
    if (-not $app.appRoleAssignmentRequired) { throw 'assignment is not required' }
    $assigned = @((Get-Graph "servicePrincipals/$($app.id)/appRoleAssignedTo").value)
    "assignment is required; $($assigned.Count) account(s) assigned"
}

Check 'Sign-in has no client secret' {
    $app = Get-Graph "applications(appId='$($azd.SIGN_IN_CLIENT_ID)')?`$select=id,passwordCredentials,keyCredentials"
    if (@($app.passwordCredentials).Count -or @($app.keyCredentials).Count) { throw 'a secret or certificate exists on the app registration' }
    $identity = @((Get-Graph "applications/$($app.id)/federatedIdentityCredentials").value)
    if ($identity.Count -ne 1) { throw "expected 1 managed identity credential, found $($identity.Count)" }
    'the web app proves who it is with its managed identity'
}

Check 'Database is serverless, with key sign-in off' {
    $database = Invoke-Az cosmosdb show --resource-group $rg --name $azd.COSMOS_ACCOUNT_NAME `
        --query '{keysOff:disableLocalAuth, capabilities:capabilities[].name}' --output json | ConvertFrom-Json
    if (-not $database.keysOff) { throw 'key sign-in is on' }
    if ($database.capabilities -notcontains 'EnableServerless') { throw 'the account is not serverless' }
    'only Microsoft Entra sign-in works, and there is no hourly charge'
}

Check 'Claims system and working store from this computer, without a key' {
    $python = Join-Path (Split-Path $PSScriptRoot -Parent) '.venv\Scripts\python.exe'
    if (-not (Test-Path $python)) { throw 'run scripts\check.ps1 first, to make .venv' }
    $env:COSMOS_ENDPOINT = $azd.COSMOS_ENDPOINT
    $env:AZURE_TENANT_ID = $azd.AZURE_TENANT_ID
    try { $result = "$(& $python (Join-Path $PSScriptRoot 'check_stores.py'))" }
    finally { Remove-Item Env:\COSMOS_ENDPOINT, Env:\AZURE_TENANT_ID }
    if ($result -notmatch '^OK') { throw $result }
    $result.Substring(3)
}

Check 'Claims system and working store from the web app, without a key' { Invoke-InWebApp 'check_stores.py' }

Check 'Model replies to this computer, without a key' {
    $token = Invoke-Az account get-access-token --scope https://ai.azure.com/.default --query accessToken --output tsv
    $body = @{ model = $azd.FOUNDRY_MODEL; input = 'Reply with the single word OK.' } | ConvertTo-Json
    $reply = Invoke-RestMethod -Method Post -Uri "$($azd.FOUNDRY_PROJECT_ENDPOINT)/openai/v1/responses" `
        -Headers @{ Authorization = "Bearer $token" } -ContentType 'application/json' -Body $body -TimeoutSec 60
    $text = ($reply.output | Where-Object { $_.type -eq 'message' }).content.text -join ' '
    "'$text' from $($reply.model), $($reply.usage.total_tokens) tokens"
}

Check 'Model replies to the web app, without a key' { Invoke-InWebApp 'webapp_model_check.py' }

Check 'The app runs on the web app' { Invoke-InWebApp 'webapp_app_check.py' }

Check 'The coordinator fills a checklist from the web app, without a key' { Invoke-InWebApp 'check_checklist.py' }

Check 'Keep-awake test' {
    if ($azd.USE_KEEP_AWAKE_CHECK -ne 'true') { return 'off, the default' }
    $id = Invoke-Az resource list --resource-group $rg --resource-type Microsoft.Insights/webtests --query '[0].id' --output tsv
    if (-not $id) { throw 'turned on, but there is no availability test' }
    $visit = (Invoke-Az resource show --ids $id --output json | ConvertFrom-Json).properties
    if (-not $visit.Enabled -or $visit.Frequency -ne 300) { throw 'the test is disabled, or not every 5 minutes' }
    if ($visit.Request.RequestUrl.TrimEnd('/') -ne $azd.WEB_APP_URL.TrimEnd('/')) { throw 'the test visits another address' }
    if ($visit.Request.FollowRedirects -or $visit.ValidationRules.ExpectedHttpStatusCode -ne 302) {
        throw 'the test must expect the redirect to sign-in'
    }
    'visits the web app every 5 minutes and expects the redirect to sign-in'
}

if ($script:failed) {
    Write-Output "$($script:failed) check(s) failed."
    exit 1
}
Write-Output 'All checks passed.'
