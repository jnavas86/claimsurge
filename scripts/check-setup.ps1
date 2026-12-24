# check-setup.ps1
# Reads your setup and prints a report. It changes nothing: no installs, no Azure resources, no settings.
#
# How to run (PowerShell, from the repository folder):
#   powershell -ExecutionPolicy Bypass -File .\scripts\check-setup.ps1
# Then copy everything it prints and paste it into Claude.
#
# The report includes your tenant ID, subscription name and sign-in name. It contains no passwords or keys.

$ErrorActionPreference = 'Continue'

function Section($title) {
    Write-Output ''
    Write-Output "=== $title ==="
}

function Show($label, [scriptblock]$block) {
    try {
        $result = & $block 2>&1 | Out-String
        $result = $result.Trim()
        if ([string]::IsNullOrWhiteSpace($result)) { $result = '(nothing returned)' }
        Write-Output "${label}: $result"
    } catch {
        Write-Output "${label}: ERROR - $($_.Exception.Message)"
    }
}

function ToolVersion($label, $command, [scriptblock]$block) {
    if (Get-Command $command -ErrorAction SilentlyContinue) {
        Show $label $block
    } else {
        Write-Output "${label}: NOT FOUND"
    }
}

Section '1. Tools'
ToolVersion 'VS Code'             'code'   { (code --version | Select-Object -First 1) }
ToolVersion 'Git'                 'git'    { git --version }
ToolVersion 'Azure CLI'           'az'     { (az version | ConvertFrom-Json).'azure-cli' }
ToolVersion 'Azure Developer CLI' 'azd'    { azd version }
ToolVersion 'Python'              'python' { python --version }
ToolVersion 'Node.js'             'node'   { node --version }
ToolVersion 'npm'                 'npm'    { npm --version }
ToolVersion 'GitHub CLI (optional)' 'gh'   { (gh --version | Select-Object -First 1) }

Section '2. Copilot skills'
$skillsRoot = Join-Path $HOME '.copilot\skills'
Write-Output "Skills folder: $skillsRoot"
foreach ($skill in 'spec-first-build', 'idea-discovery', 'frontend-design') {
    $path = Join-Path $skillsRoot "$skill\SKILL.md"
    if (Test-Path $path) { Write-Output "${skill}: found" } else { Write-Output "${skill}: NOT FOUND at $path" }
}

Section '3. Repository'
Show 'Current folder' { (Get-Location).Path }
if (Get-Command git -ErrorAction SilentlyContinue) {
    Show 'Git remote' { git remote -v }
    Show 'Git branch' { git branch --show-current }
}
foreach ($file in 'spec.md', 'plan.md', 'decisions.md', 'README.md', '.github\copilot-instructions.md', '.vscode\mcp.json') {
    if (Test-Path $file) { Write-Output "${file}: found" } else { Write-Output "${file}: NOT FOUND" }
}

if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    Section 'Azure'
    Write-Output 'Azure CLI not found, so the Azure checks were skipped.'
    exit
}

Section '4. Azure sign-in'
$azureFile = Join-Path $HOME '.copilot\claimsurge-azure.local.md'
Write-Output "Compare what follows with the tenant and subscription in $azureFile"
if (Test-Path $azureFile) { Write-Output 'Azure details file: found' } else { Write-Output 'Azure details file: NOT FOUND' }
$account = $null
try { $account = az account show 2>$null | ConvertFrom-Json } catch { }
if (-not $account) {
    Write-Output 'Not signed in. Run:  az login --tenant <the tenant in your Azure details file>'
    Write-Output 'Then run this script again.'
    exit
}
Write-Output "Signed in as:   $($account.user.name)"
Write-Output "Tenant ID:      $($account.tenantId)"
Write-Output "Tenant domain:  $($account.tenantDefaultDomain)"
Write-Output "Subscription:   $($account.name)"
$subId = $account.id

Section '5. Your roles on the subscription'
Show 'Roles' { az role assignment list --assignee $account.user.name --scope "/subscriptions/$subId" --include-inherited --query "[].roleDefinitionName" -o tsv }

Section '6. Resource groups'
Show 'Existing groups' { az group list --query "[].name" -o tsv }
Show 'rg-claimsurge already exists' { az group exists --name rg-claimsurge }

Section '7. Policies applied to the subscription'
Write-Output 'These can block settings the setup script needs.'
Show 'Policy assignments' { az policy assignment list --disable-scope-strict-match --query "[].{name:displayName, enforcement:enforcementMode, scope:scope}" -o table }

Section '8. Azure services registered for the subscription'
foreach ($provider in 'Microsoft.CognitiveServices', 'Microsoft.Web', 'Microsoft.DocumentDB', 'Microsoft.Storage', 'Microsoft.Insights', 'Microsoft.OperationalInsights') {
    Show $provider { az provider show --namespace $provider --query registrationState -o tsv }
}

Section '9. Model quota in East US 2'
Write-Output 'Rows for chat models. "limit" above "used" means there is room.'
Show 'Quota' { az cognitiveservices usage list --location eastus2 --query "[?contains(name.value, 'gpt')].{model:name.value, used:currentValue, limit:limit}" -o table }

Section 'Done'
Write-Output 'Copy everything above and paste it into Claude.'
