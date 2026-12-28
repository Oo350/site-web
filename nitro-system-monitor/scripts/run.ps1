[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "Environnement virtuel absent. Exécutez d'abord scripts/install.ps1."
}
Set-Location $projectRoot
& $venvPython -m nitro_monitor
exit $LASTEXITCODE
