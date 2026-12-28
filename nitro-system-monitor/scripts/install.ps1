[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $projectRoot

if (-not (Test-Path ".venv")) {
    if (Get-Command py -ErrorAction SilentlyContinue) {
        & py -3.12 -m venv .venv
    }
    elseif (Get-Command python -ErrorAction SilentlyContinue) {
        & python -m venv .venv
    }
    else {
        throw "Python introuvable. Installez Python 3.12 depuis python.org."
    }
    if ($LASTEXITCODE -ne 0) {
        throw "La création de l'environnement virtuel a échoué."
    }
}

$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
$version = & $venvPython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($version -notlike "3.12*") {
    throw "Python 3.12 est requis ; version détectée : $version"
}

& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) {
    throw "La mise à jour de pip a échoué."
}

Push-Location $projectRoot
try {
    & $venvPython -m pip install -e ".[dev]"
}
finally {
    Pop-Location
}
if ($LASTEXITCODE -ne 0) {
    throw "L'installation des dépendances a échoué."
}

Write-Host "NITRO SYSTEM MONITOR est installé dans $projectRoot\.venv"
