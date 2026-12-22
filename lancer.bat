@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Lance d'abord installer.ps1
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m ostal_tableau.lanceur
if errorlevel 1 pause
