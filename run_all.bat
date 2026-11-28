@echo off
cd /d D:\ibkr-smallcap-scanner
title IBKR Small-Cap Scanner
set IBKR_PORT=
echo Which account is TWS logged into?
echo   1 = Paper (port 7497)
echo   2 = Live  (port 7496, scan only, Read-Only API on)
set /p CHOICE=Enter 1 or 2: 
if "%CHOICE%"=="1" set IBKR_PORT=7497
if "%CHOICE%"=="2" set IBKR_PORT=7496
if not defined IBKR_PORT (
    echo Invalid choice.
    goto :end
)
echo.
echo Using port %IBKR_PORT%
echo.

echo [0/3] Checking that TWS is listening on port %IBKR_PORT%...
powershell -NoProfile -Command "if (-not (Test-NetConnection 127.0.0.1 -Port %IBKR_PORT% -InformationLevel Quiet)) { exit 1 }"
if errorlevel 1 (
    echo.
    echo ERROR: TWS is not reachable on port %IBKR_PORT%.
    echo Open TWS, log in, and check that the API is enabled.
    goto :end
)