@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m ostal_tableau.lanceur --stop
timeout /t 2 >nul
