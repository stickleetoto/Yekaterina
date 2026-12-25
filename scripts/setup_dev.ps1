# Check, and with -Install prepare, a Windows machine for developing Yekaterina.
#
#   powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\setup_dev.ps1 -Install -GitName NAME -GitEmail ID+NAME@users.noreply.github.com
#
# Without -Install nothing is changed. -Install adds the pinned Rust toolchain
# and the Python packages, enables the pre-push address check and, when given,
# sets the commit identity of this clone only. Programs (git, rustup, Visual
# Studio Build Tools, Python, GitHub CLI) are never installed here: the script
# prints the winget command for each missing one.
param([switch]$Install, [string]$GitName, [string]$GitEmail)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
$script:missing = 0
function Report($ok, $what, $hint) {
  if ($ok) { Write-Host "ok       $what" } else { $script:missing++; Write-Host "MISSING  $what"; if ($hint) { Write-Host "         $hint" } }
}
function Has($name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }

Report (Has git) 'git' 'winget install Git.Git'
Report (Has rustup) 'rustup' 'winget install Rustlang.Rustup'
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vc = if (Test-Path $vswhere) { & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath }
Report ([bool]$vc) 'MSVC linker (C++ build tools)' 'winget install Microsoft.VisualStudio.2022.BuildTools --override "--wait --passive --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"'
$py = $false
if (Has python) { $ErrorActionPreference = 'Continue'; python -c "import sys; sys.exit(sys.version_info < (3, 11))" 2>$null; $py = ($LASTEXITCODE -eq 0); $ErrorActionPreference = 'Stop' }
Report $py 'Python 3.11 or newer' 'winget install Python.Python.3.13'
Report (Has gh) 'GitHub CLI (for pull requests and releases)' 'winget install GitHub.cli, then: gh auth login'

$ErrorActionPreference = 'Continue'
if ($Install) {
  if ($script:missing) { Write-Host "`nInstall the missing programs first, open a new terminal, and run this again."; exit 1 }
  rustup toolchain install --no-self-update
  if ($LASTEXITCODE) { exit 1 }
  python -m pip install --quiet -r requirements-dev.txt
  if ($LASTEXITCODE) { exit 1 }
  git config core.hooksPath .githooks
  if ($GitName) { git config user.name $GitName }
  if ($GitEmail) { git config user.email $GitEmail }
}
if (Has python) {
  python -c "import tiktoken, scipy, numpy, mpmath, statsmodels, psutil" 2>$null
  Report ($LASTEXITCODE -eq 0) 'Python packages' 'run with -Install, or: python -m pip install -r requirements-dev.txt'
}
Report ((git config core.hooksPath) -eq '.githooks') 'pre-push address check' 'run with -Install, or: git config core.hooksPath .githooks'
Report ((git config user.email) -match 'noreply') 'noreply commit address in effect' 'run with -Install -GitName ... -GitEmail ...'
if (Has python) {
  $cpu = (Get-CimInstance Win32_Processor | Select-Object -First 1)
  Write-Host ("`nCPU: {0}, {1} cores, {2} threads" -f $cpu.Name.Trim(), $cpu.NumberOfCores, $cpu.NumberOfLogicalProcessors)
}
if ($script:missing) { Write-Host "$($script:missing) item(s) missing"; exit 1 }
Write-Host 'Ready. Next: python scripts/local_ci.py'
