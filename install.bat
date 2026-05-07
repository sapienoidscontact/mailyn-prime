@echo off
setlocal EnableDelayedExpansion
title Palawan Creator — Setup
color 0A

echo.
echo  ============================================================
echo     PALAWAN CREATOR  ^|  First-Time Install
echo  ============================================================
echo.

:: ── Step 1: Docker check ─────────────────────────────────────────────────────
echo  [1/5]  Checking Docker Desktop...
docker --version >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo  ERROR: Docker is not installed or not in PATH.
    echo.
    echo  Download and install Docker Desktop from:
    echo  https://www.docker.com/products/docker-desktop
    echo.
    echo  After installing, restart your PC and run install.bat again.
    echo.
    pause
    exit /b 1
)

docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo  ERROR: Docker Desktop is installed but not running.
    echo.
    echo  Please:
    echo    1. Open Docker Desktop from the Start Menu
    echo    2. Wait for the whale icon in the taskbar to stop animating
    echo    3. Run install.bat again
    echo.
    pause
    exit /b 1
)
echo         Docker is running.

:: ── Step 2: .env check ───────────────────────────────────────────────────────
echo.
echo  [2/5]  Checking environment file...

if not exist ".env" (
    if exist ".env.example" (
        copy /Y ".env.example" ".env" >nul
        echo         Created .env from template.
    ) else (
        echo         Creating .env file...
        (
            echo FERNET_KEY=dSwaC1AtYePxdhyBxEOEs73DXzuKy32xeEBZGY719Uc=
            echo GEMINI_API_KEY=
            echo PUBLIC_BASE_URL=
        ) > .env
    )
)

:: Warn if GEMINI_API_KEY is empty
findstr /i "GEMINI_API_KEY=." .env >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo  ============================================================
    echo   WARNING: GEMINI_API_KEY is not set in .env
    echo  ============================================================
    echo.
    echo   The app will only use Ollama ^(local AI, ~2 GB download^).
    echo   For best results, get a FREE Gemini key at:
    echo   https://aistudio.google.com/apikey
    echo.
    echo   Then open .env in Notepad and paste it after GEMINI_API_KEY=
    echo.
    echo   Press any key to continue without it, or close this window
    echo   to add your key first.
    echo.
    pause
) else (
    echo         .env is configured.
)

:: ── Step 3: Build containers ─────────────────────────────────────────────────
echo.
echo  [3/5]  Building and starting containers...
echo         First run downloads ~1 GB and takes 5-15 minutes.
echo         Please wait — do not close this window.
echo.

docker compose up --build -d
if %errorlevel% neq 0 (
    echo.
    echo  ============================================================
    echo   ERROR: Docker build failed.
    echo  ============================================================
    echo.
    echo   Common causes:
    echo     - Docker Desktop ran out of disk space
    echo     - No internet connection during build
    echo     - Port 8000 is already in use by another app
    echo.
    echo   To check what's using port 8000, run:
    echo     netstat -ano ^| findstr :8000
    echo.
    pause
    exit /b 1
)
echo.
echo         Containers started.

:: ── Step 4: Pull Ollama model ─────────────────────────────────────────────────
echo.
echo  [4/5]  Downloading AI model (llama3.2 ~2 GB — one time only)...
echo         This may take 5-20 minutes depending on your connection.
echo.

docker compose exec ollama ollama pull llama3.2
if %errorlevel% neq 0 (
    echo.
    echo         Could not download llama3.2 right now.
    echo         The app will use your Gemini key instead.
    echo         You can try again later with:
    echo           docker compose exec ollama ollama pull llama3.2
    echo.
)

:: ── Step 5: Wait for app to be ready ─────────────────────────────────────────
echo.
echo  [5/5]  Waiting for app to be ready...

set TRIES=0
:wait_loop
set /a TRIES+=1
if %TRIES% gtr 40 (
    echo.
    echo  ============================================================
    echo   App is taking too long to start. Checking logs...
    echo  ============================================================
    echo.
    docker compose logs --tail=30 app
    echo.
    echo   If you see errors above, run: docker compose logs app
    echo   Or open Docker Desktop and check the container logs there.
    echo.
    pause
    exit /b 1
)
timeout /t 3 /nobreak >nul
curl -sf http://localhost:8000/api/health >nul 2>&1
if %errorlevel% neq 0 goto wait_loop

:: ── Done ─────────────────────────────────────────────────────────────────────
echo.
echo  ============================================================
echo   Installation complete! Opening your app...
echo  ============================================================
echo.
echo   App URL  :  http://localhost:8000
echo.
echo   NEXT STEPS inside the app:
echo     1. API Keys  ^>  add your Gemini key, Pexels, Instagram
echo     2. LLM Manager  ^>  click Test to verify your keys work
echo     3. Automation  ^>  click Start Automation
echo.
echo   To stop the app  :  double-click stop.bat
echo   To start again   :  double-click start.bat
echo.
start http://localhost:8000
pause
