@echo off
title Palawan Creator — Starting...
color 0A

echo.
echo  ============================================================
echo     PALAWAN CREATOR  ^|  Starting
echo  ============================================================
echo.

docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo  ERROR: Docker Desktop is not running.
    echo  Please start Docker Desktop, then run start.bat again.
    echo.
    pause
    exit /b 1
)

echo  Starting containers...
docker compose up -d
if %errorlevel% neq 0 (
    echo  ERROR: Could not start containers.
    pause
    exit /b 1
)

echo  Waiting for app...
:wait_loop
timeout /t 3 /nobreak >nul
curl -sf http://localhost:8000/api/health >nul 2>&1
if %errorlevel% neq 0 goto wait_loop

echo.
echo  App is ready at: http://localhost:8000
echo.
start http://localhost:8000
exit
