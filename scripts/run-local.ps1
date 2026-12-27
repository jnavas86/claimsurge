# run-local.ps1
# Runs ClaimSurge on this computer in local mode, without sign-in, at http://localhost:8000.
# Only this computer can reach it. Press Ctrl+C to stop.
# Its data is made up and kept in memory, so nothing in Azure is read or written, and it starts over each time.
#
# Run in PowerShell from the repository folder:
#   powershell -ExecutionPolicy Bypass -File .\scripts\run-local.ps1

$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'build.ps1')

Write-Output ''
Write-Output 'ClaimSurge: http://localhost:8000 (local mode, no sign-in). Press Ctrl+C to stop.'
$env:CLAIMSURGE_LOCAL_MODE = '1'
try {
    .venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
} finally {
    Remove-Item Env:\CLAIMSURGE_LOCAL_MODE
}
