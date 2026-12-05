@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run start.bat first.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" -m belegflow.maintenance_entry
if errorlevel 1 (
    pause
    exit /b 1
)
endlocal
