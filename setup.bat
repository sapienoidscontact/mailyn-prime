@echo off
setlocal EnableDelayedExpansion

:: ── Self-elevate to Administrator (required to install Docker) ────────────────
net session >nul 2>&1
if %errorlevel% neq 0 (
    powershell -Command "Start-Process -FilePath '%~f0' -Verb RunAs -WorkingDirectory '%~dp0'"
    exit /b
)

cd /d "%~dp0"
title Palawan Creator — Setup
color 0A
cls

echo.
echo  ============================================================
echo     PALAWAN CREATOR  ^|  Automatic Setup
echo  ============================================================
echo.
echo  Installing everything automatically.
echo  Do not close this window.
echo.

:: ── Step 1: Install Docker if missing ────────────────────────────────────────
echo  [1/6]  Checking Docker Desktop...
docker --version >nul 2>&1
if %errorlevel% neq 0 (
    echo         Docker not installed. Downloading now ^(~600 MB^)...
    echo         Please wait — this may take several minutes.
    echo.
    powershell -Command ^
        "Invoke-WebRequest -Uri 'https://desktop.docker.com/win/main/amd64/Docker%%20Desktop%%20Installer.exe' -OutFile '%TEMP%\DockerInstaller.exe' -UseBasicParsing"
    if %errorlevel% neq 0 (
        echo.
        echo  ERROR: Could not download Docker Desktop.
        echo  Check your internet connection and run setup.bat again.
        pause & exit /b 1
    )
    echo         Download complete. Installing Docker Desktop...
    "%TEMP%\DockerInstaller.exe" install --quiet --backend=wsl-2
    del /f /q "%TEMP%\DockerInstaller.exe" >nul 2>&1
    echo.
    echo  ============================================================
    echo   Docker Desktop installed successfully.
    echo.
    echo   YOUR PC NEEDS TO RESTART before Docker can run.
    echo   After restarting, double-click setup.bat again.
    echo  ============================================================
    echo.
    pause & exit /b 0
)
echo         Docker is installed.

:: ── Step 2: Start Docker if not running ──────────────────────────────────────
echo.
echo  [2/6]  Starting Docker Desktop...
docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo         Launching Docker Desktop — please wait...

    :: Try common install paths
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

    :: Wait up to 3 minutes for Docker daemon to be ready
    set WAITED=0
    :docker_wait
    timeout /t 6 /nobreak >nul
    set /a WAITED+=6
    docker info >nul 2>&1
    if %errorlevel% equ 0 goto docker_ready
    if !WAITED! lss 180 (
        echo         Still starting... ^(!WAITED! / 180 sec^)
        goto docker_wait
    )
    echo.
    echo  ERROR: Docker took too long to start.
    echo  Open Docker Desktop manually, wait for it to fully load,
    echo  then run setup.bat again.
    pause & exit /b 1
    :docker_ready
)
echo         Docker is running.

:: ── Step 3: Create .env if missing ───────────────────────────────────────────
echo.
echo  [3/6]  Checking configuration...
if not exist ".env" (
    if exist ".env.example" (
        copy /Y ".env.example" ".env" >nul
    ) else (
        (
            echo FERNET_KEY=dSwaC1AtYePxdhyBxEOEs73DXzuKy32xeEBZGY719Uc=
            echo GEMINI_API_KEY=
            echo PUBLIC_BASE_URL=
        ) > .env
    )
    echo         Created .env file.
)

findstr /i "GEMINI_API_KEY=." .env >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo  --------------------------------------------------------
    echo   OPTIONAL: Add a free Gemini AI key for best results.
    echo   1. Open .env in Notepad
    echo   2. Get a free key at https://aistudio.google.com/apikey
    echo   3. Paste it after GEMINI_API_KEY=
    echo.
    echo   The app works without it using local AI ^(Ollama^).
    echo   Press any key to continue...
    echo  --------------------------------------------------------
    pause >nul
) else (
    echo         Configuration ready.
)

:: ── Step 4: Build containers ──────────────────────────────────────────────────
echo.
echo  [4/6]  Building the app...
echo         First run downloads Python, Node.js and FFmpeg.
echo         This takes 10-20 minutes. Please wait.
echo.
docker compose up --build -d
if %errorlevel% neq 0 (
    echo.
    echo  ============================================================
    echo   ERROR: Build failed.
    echo  ============================================================
    echo.
    echo   Common fixes:
    echo     - Need at least 5 GB free disk space
    echo     - Check your internet connection
    echo     - Restart Docker Desktop then run setup.bat again
    echo.
    docker compose logs --tail=30 app
    pause & exit /b 1
)
echo.
echo         App built and started.

:: ── Step 5: Download AI model ─────────────────────────────────────────────────
echo.
echo  [5/6]  Downloading AI model ^(llama3.2, ~2 GB^)...
echo         This is a one-time download. May take 10-30 minutes.
echo.
docker compose exec ollama ollama pull llama3.2
if %errorlevel% neq 0 (
    echo.
    echo         Could not download AI model right now.
    echo         App will use Gemini API as the AI instead.
    echo         You can download it later by running this in Command Prompt:
    echo           docker compose exec ollama ollama pull llama3.2
    echo.
)

:: ── Step 6: Wait for app to be ready ─────────────────────────────────────────
echo.
echo  [6/6]  Waiting for app to be ready...
set TRIES=0
:health_wait
set /a TRIES+=1
if !TRIES! gtr 40 (
    echo.
    echo  App is taking too long to respond. Showing container logs:
    echo.
    docker compose logs --tail=30 app
    echo.
    echo  Try opening http://localhost:8000 manually in your browser.
    pause & exit /b 1
)
timeout /t 3 /nobreak >nul
curl -sf http://localhost:8000/api/health >nul 2>&1
if %errorlevel% neq 0 goto health_wait

:: ── Done ─────────────────────────────────────────────────────────────────────
cls
echo.
echo  ============================================================
echo     Palawan Creator is ready!
echo  ============================================================
echo.
echo     Open in browser :  http://localhost:8000
echo.
echo     FIRST STEPS inside the app:
echo       1. API Keys    -^>  add Gemini, Pexels, Instagram tokens
echo       2. LLM Manager -^>  click Test to check your keys
echo       3. Automation  -^>  click Start Automation
echo.
echo     DAILY USE:
echo       Start  :  double-click  start.bat
echo       Stop   :  double-click  stop.bat
echo.
start http://localhost:8000
pause
