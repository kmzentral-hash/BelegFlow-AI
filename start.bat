@echo off
setlocal
cd /d "%~dp0"
title BelegFlow AI - STUDIO M360

powershell.exe -NoProfile -File "%~dp0scripts\launch.ps1"

if errorlevel 1 (
    echo.
    echo BelegFlow startup failed.
    pause
    exit /b 1
)

endlocal
