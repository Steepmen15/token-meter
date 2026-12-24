@echo off
setlocal
chcp 65001 >nul
title Token Meter
cd /d "%~dp0"

rem A comfortable 120x50 window for the dashboard. Comment out to keep your own size.
mode con: cols=120 lines=50 >nul 2>nul

set "PYTHONUTF8=1"
set "PY="
where py >nul 2>nul && py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY (
    where python >nul 2>nul && set "PY=python"
)
if not defined PY (
    echo.
    echo Python 3.10+ was not found. Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH", then run TokenMeter.cmd again.
    echo.
    pause
    exit /b 1
)

%PY% -m tokemeter %*
set "EXITCODE=%errorlevel%"
if not "%EXITCODE%"=="0" (
    echo.
    echo Token Meter exited with code %EXITCODE%.
    pause
)
endlocal & exit /b %EXITCODE%
