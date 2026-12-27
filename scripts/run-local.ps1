# run-local.ps1
# Runs ClaimSurge on this computer in local mode, without sign-in, at http://localhost:8000.
# Only this computer can reach it. Press Ctrl+C to stop.
# The claims system is the one in Azure, set up by `azd up`. It is reached without a key, as the account
# that ran `azd up` (`azd auth login`). Without that setup, everything else still runs.
# With the network security perimeter, your computer also has to be listed by its address (see README).
#
# Run in PowerShell from the repository folder:
#   powershell -ExecutionPolicy Bypass -File .\scripts\run-local.ps1

$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'build.ps1')

$azd = $null
if (Get-Command azd -ErrorAction SilentlyContinue) {
    $ErrorActionPreference = 'Continue'  # azd writes to the error stream when nothing is set up yet
    $values = azd env get-values --output json 2>$null
    if ($LASTEXITCODE -eq 0) { $azd = "$values" | ConvertFrom-Json }
    $ErrorActionPreference = 'Stop'
}

Write-Output ''
if ($azd.COSMOS_ENDPOINT) {
    $env:COSMOS_ENDPOINT = $azd.COSMOS_ENDPOINT
    $env:AZURE_TENANT_ID = $azd.AZURE_TENANT_ID
} else {
    Write-Output 'No claims system is set up in this folder (see azd up), so its screen will say so.'
}
Write-Output 'ClaimSurge: http://localhost:8000 (local mode, no sign-in). Press Ctrl+C to stop.'
$env:CLAIMSURGE_LOCAL_MODE = '1'
try {
    .venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
} finally {
    Remove-Item Env:\CLAIMSURGE_LOCAL_MODE
    Remove-Item Env:\COSMOS_ENDPOINT, Env:\AZURE_TENANT_ID -ErrorAction SilentlyContinue
}
