@echo off
title Palawan Creator — Starting
color 0A

echo.
echo  ============================================================
echo     PALAWAN CREATOR  ^|  Starting
echo  ============================================================
echo.

:: Docker check
docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo  ERROR: Docker Desktop is not running.
    echo.
    echo  Open Docker Desktop from the Start Menu,
    echo  wait for it to fully load, then run start.bat again.
    echo.
    pause
    exit /b 1
)

:: Start containers (no rebuild — fast)
echo  Starting containers...
docker compose up -d
if %errorlevel% neq 0 (
    echo.
    echo  ERROR: Could not start. Try running install.bat instead.
    echo.
    pause
    exit /b 1
)

:: Wait with timeout
echo  Waiting for app to be ready...
set TRIES=0
:wait_loop
set /a TRIES+=1
if %TRIES% gtr 30 (
    echo.
    echo  App is slow to start. Check Docker Desktop for errors.
    echo  Trying to open anyway...
    goto open
)
timeout /t 3 /nobreak >nul
curl -sf http://localhost:8000/api/health >nul 2>&1
if %errorlevel% neq 0 goto wait_loop

:open
echo  Ready.
echo.
start http://localhost:8000
exit
