# check-azure.ps1
# Checks the Azure setup. It creates nothing in Azure.
#   1. Key sign-in is turned off on the Foundry resource.
#   2. The budget and its email alerts exist.
#   3. The web app answers.
#   4. The model replies to a call from this computer, without a key.
#   5. The model replies to a call from inside the web app, without a key.
#
# Run after `azd up`, in PowerShell from the repository folder:
#   powershell -ExecutionPolicy Bypass -File .\scripts\check-azure.ps1
# If a model check fails just after the first setup, wait 5 minutes and run it again.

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

Check 'The web app answers' {
    $response = Invoke-WebRequest -Uri $azd.WEB_APP_URL -UseBasicParsing -TimeoutSec 240
    "HTTP $($response.StatusCode) from $($azd.WEB_APP_URL)"
}

Check 'Model replies to this computer, without a key' {
    $token = Invoke-Az account get-access-token --scope https://ai.azure.com/.default --query accessToken --output tsv
    $body = @{ model = $azd.FOUNDRY_MODEL; input = 'Reply with the single word OK.' } | ConvertTo-Json
    $reply = Invoke-RestMethod -Method Post -Uri "$($azd.FOUNDRY_PROJECT_ENDPOINT)/openai/v1/responses" `
        -Headers @{ Authorization = "Bearer $token" } -ContentType 'application/json' -Body $body -TimeoutSec 60
    $text = ($reply.output | Where-Object { $_.type -eq 'message' }).content.text -join ' '
    "'$text' from $($reply.model), $($reply.usage.total_tokens) tokens"
}

Check 'Model replies to the web app, without a key' {
    $code = Get-Content -Raw -Path (Join-Path $PSScriptRoot 'webapp_model_check.py')
    $encoded = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($code))
    $file = "claimsurge-check-$(Get-Date -Format 'yyyyMMddHHmmss').txt"

    # `az webapp exec` only starts the command, so the script writes its answer to a file that is read back.
    Invoke-Az webapp exec --resource-group $rg --name $azd.WEB_APP_NAME --mode execute --shell /bin/sh `
        --shell-command "echo $encoded | base64 -d | python3 > /home/LogFiles/$file 2>&1" --only-show-errors | Out-Null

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
    if ($result -notmatch '^OK') { throw "no reply from inside the web app. $result" }
    $result.Trim().Substring(3)
}

if ($script:failed) {
    Write-Output "$($script:failed) check(s) failed."
    exit 1
}
Write-Output 'All checks passed.'
