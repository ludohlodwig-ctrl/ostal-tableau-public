# Bordéo Tableau - installation sous Windows
# Lancer depuis le dossier du projet :
#   powershell -ExecutionPolicy Bypass -File .\installer.ps1

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host "=== Bordéo Tableau : installation ===" -ForegroundColor Cyan

# 1. Python
$py = Get-Command py -ErrorAction SilentlyContinue
if ($py) { $python = "py" } else {
    $py = Get-Command python -ErrorAction SilentlyContinue
    if (-not $py) {
        Write-Host "Python est introuvable. Installe-le depuis python.org (coche 'Add to PATH')." -ForegroundColor Red
        exit 1
    }
    $python = "python"
}
& $python --version

# 2. Environnement virtuel
if (-not (Test-Path ".venv")) {
    Write-Host "Création de l'environnement virtuel .venv ..."
    & $python -m venv .venv
}
$venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"

# 3. Dépendances
Write-Host "Installation des dépendances ..."
& $venvPy -m pip install --upgrade pip --quiet
& $venvPy -m pip install -r requirements.txt --quiet

# 4. Vérification
Write-Host "Vérification (tests) ..."
& $venvPy -m pytest -q tests
if ($LASTEXITCODE -ne 0) {
    Write-Host "Des tests échouent : envoie-moi le message ci-dessus." -ForegroundColor Yellow
} else {
    Write-Host "Tests OK." -ForegroundColor Green
}

Write-Host ""
Write-Host "Installation terminée. Pour lancer : double-clic sur lancer.bat" -ForegroundColor Green
