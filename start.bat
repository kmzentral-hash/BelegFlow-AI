@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "ERRORLEVEL="
set "belegflow_mode=start"

if not "%~2"=="" goto invalid_arguments
if "%~1"=="" goto enter_project
if /I "%~1"=="--no-browser" goto headless
if /I "%~1"=="--check-only" goto check_mode
if /I "%~1"=="--help" goto help
if /I "%~1"=="-h" goto help
goto invalid_arguments

:headless
set "belegflow_mode=headless"
goto enter_project

:check_mode
set "belegflow_mode=check"

:enter_project
pushd "%~dp0" || goto invalid_directory
set "belegflow_python=%CD%\.venv\Scripts\python.exe"
set "belegflow_exit=0"
if "%belegflow_mode%"=="check" goto check_only

rem With a healthy environment, start directly without running a PowerShell script.
if not exist "%belegflow_python%" goto bootstrap
call :check_runtime
if errorlevel 1 goto bootstrap
if "%belegflow_mode%"=="headless" goto start_headless
"%belegflow_python%" -B -m belegflow.server_entry --open-browser
set "belegflow_exit=%errorlevel%"
goto finish_start

:start_headless
"%belegflow_python%" -B -m belegflow.server_entry
set "belegflow_exit=%errorlevel%"
goto finish_start

:bootstrap
set "belegflow_powershell=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if "%belegflow_mode%"=="headless" goto bootstrap_headless
"%belegflow_powershell%" -NoProfile -File "%CD%\scripts\launch.ps1"
set "belegflow_exit=%errorlevel%"
goto finish_start

:bootstrap_headless
"%belegflow_powershell%" -NoProfile -File "%CD%\scripts\launch.ps1" -NoBrowser
set "belegflow_exit=%errorlevel%"
goto finish_start

:check_only
if not exist "%belegflow_python%" goto missing_environment
call :check_runtime
set "belegflow_exit=%errorlevel%"
if not "%belegflow_exit%"=="0" goto dependency_error
echo BelegFlow AI: lokaler Laufzeitcheck bestanden. Kein Server gestartet.
goto finish

:missing_environment
>&2 echo BelegFlow AI: Lokale Python-Umgebung .venv fehlt; nichts wurde installiert.
set "belegflow_exit=1"
goto finish

:dependency_error
>&2 echo BelegFlow AI: Lokale Python-Umgebung nicht lauffaehig; nichts wurde repariert.
goto finish

:finish_start
if not "%belegflow_exit%"=="0" >&2 echo BelegFlow AI: Start fehlgeschlagen.

:finish
popd
endlocal & exit /b %belegflow_exit%

:invalid_directory
>&2 echo BelegFlow AI: Projektordner nicht erreichbar.
endlocal & exit /b 1

:invalid_arguments
>&2 echo BelegFlow AI: Unbekannte oder zu viele Optionen.
>&2 echo Verwendung: start.bat [--no-browser ^| --check-only ^| --help]
endlocal & exit /b 2

:help
echo Verwendung: start.bat [--no-browser ^| --check-only ^| --help]
echo   --no-browser   Server starten, Browser nicht oeffnen
echo   --check-only   Vorhandene lokale Laufzeit pruefen, nichts installieren oder starten
echo   --help         Hilfe anzeigen
endlocal & exit /b 0

:check_runtime
"%belegflow_python%" -B -c "import uvicorn, belegflow.main, sqlcipher3, reportlab, openpyxl, pypdfium2, docx, PIL, defusedxml" >nul 2>nul
if errorlevel 1 exit /b %errorlevel%
"%belegflow_python%" -B -m pip --isolated --disable-pip-version-check --no-cache-dir check >nul 2>nul
exit /b %errorlevel%
