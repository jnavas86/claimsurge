# build.ps1
# Gets this computer ready: the Python environment, the packages and the built screens.
# run-local.ps1 and check.ps1 run it first. It touches nothing in Azure.

$ErrorActionPreference = 'Stop'
Set-Location -Path (Split-Path -Path $PSScriptRoot -Parent)

function Invoke-Step($what, [scriptblock]$command) {
    Write-Output "== $what"
    & $command
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)" }
}

if (-not (Test-Path .venv\Scripts\python.exe)) {
    Invoke-Step 'Make the Python environment' { py -V:3.12 -m venv .venv }
}
Invoke-Step 'Install Python packages' {
    .venv\Scripts\python.exe -m pip install --quiet --disable-pip-version-check -r tests\requirements.txt
}
Invoke-Step 'Install screen packages' { npm ci --prefix web --no-audit --no-fund }
Invoke-Step 'Type-check and build the screens' { npm run build --prefix web }
