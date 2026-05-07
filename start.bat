@echo off
setlocal EnableDelayedExpansion
title Palawan Creator — Starting
color 0A

echo.
echo  Starting Palawan Creator...
echo.

:: Check Docker is installed
docker --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  Docker is not installed. Please run setup.bat first.
    pause & exit /b 1
)

:: Start Docker Desktop if not running
docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo  Starting Docker Desktop...

    set "DOCKER_EXE="
    if exist "C:\Program Files\Docker\Docker\Docker Desktop.exe" (
        set "DOCKER_EXE=C:\Program Files\Docker\Docker\Docker Desktop.exe"
    )
    if exist "%LOCALAPPDATA%\Programs\Docker\Docker\Docker Desktop.exe" (
        set "DOCKER_EXE=%LOCALAPPDATA%\Programs\Docker\Docker\Docker Desktop.exe"
    )
    if defined DOCKER_EXE (
        start "" "!DOCKER_EXE!"
    ) else (
        powershell -Command "Start-Process 'Docker Desktop'"
    )

    set WAITED=0
    :docker_wait
    timeout /t 6 /nobreak >nul
    set /a WAITED+=6
    docker info >nul 2>&1
    if %errorlevel% equ 0 goto docker_ready
    if !WAITED! lss 120 (
        echo  Waiting for Docker... ^(!WAITED! sec^)
        goto docker_wait
    )
    echo  Docker took too long. Try opening Docker Desktop manually.
    pause & exit /b 1
    :docker_ready
    echo  Docker is ready.
)

:: Start app containers
echo  Starting app...
docker compose up -d
if %errorlevel% neq 0 (
    echo  Could not start. Try running setup.bat instead.
    pause & exit /b 1
)

:: Wait for health
set TRIES=0
:health_wait
set /a TRIES+=1
if !TRIES! gtr 30 (
    echo  App is slow — opening anyway.
    goto open
)
timeout /t 3 /nobreak >nul
curl -sf http://localhost:8000/api/health >nul 2>&1
if %errorlevel% neq 0 goto health_wait

:open
echo  Ready. Opening browser...
echo.
start http://localhost:8000
exit
