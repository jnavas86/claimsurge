# check.ps1
# The fast checks, in one command. They call no model, touch nothing in Azure and cost nothing.
#   1. The screens pass the type check and build.
#   2. The checks in tests\fast pass.
# Azure is checked separately, by check-azure.ps1.
#
# Run in PowerShell from the repository folder:
#   powershell -ExecutionPolicy Bypass -File .\scripts\check.ps1

$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'build.ps1')

Write-Output '== Run the fast checks'
.venv\Scripts\python.exe -m pytest -q
if ($LASTEXITCODE -ne 0) { throw 'The fast checks failed.' }
Write-Output 'All fast checks passed.'
