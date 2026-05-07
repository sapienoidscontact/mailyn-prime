@echo off
setlocal EnableDelayedExpansion
title Palawan Creator — First-Time Setup
color 0A

echo.
echo  ============================================================
echo     PALAWAN CREATOR  ^|  First-Time Install
echo  ============================================================
echo.

:: ── Step 1: Docker check ─────────────────────────────────────────────────────
echo  [1/5]  Checking Docker Desktop...
docker info >nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo         ERROR: Docker Desktop is not running!
    echo.
    echo         Please:
    echo           1. Download Docker Desktop: https://www.docker.com/products/docker-desktop
    echo           2. Install it and start it
    echo           3. Run install.bat again
    echo.
    pause
    exit /b 1
)
echo         Docker is running.

:: ── Step 2: .env check ───────────────────────────────────────────────────────
echo.
echo  [2/5]  Checking environment file...
if not exist ".env" (
    echo         .env not found — copying from .env.example...
    copy /Y ".env.example" ".env" >nul
    echo.
    echo         ACTION NEEDED:
    echo           Open .env in Notepad and add your GEMINI_API_KEY.
    echo           Get a free key at: https://aistudio.google.com/apikey
    echo.
    echo         After adding your key, run install.bat again.
    echo.
    pause
    exit /b 1
)

:: Check if GEMINI_API_KEY is empty
for /f "tokens=2 delims==" %%A in ('findstr /i "GEMINI_API_KEY" .env') do set GKEY=%%A
if "!GKEY!"=="" (
    echo.
    echo         WARNING: GEMINI_API_KEY is empty in .env
    echo         The app will run on Ollama only.
    echo         For better reliability, add your Gemini key to .env
    echo.
) else (
    echo         .env is configured.
)

:: ── Step 3: Build containers ─────────────────────────────────────────────────
echo.
echo  [3/5]  Building containers...
echo         ^(First run takes 3-10 minutes — downloading Python, FFmpeg, Node^)
echo.
docker compose up --build -d
if %errorlevel% neq 0 (
    echo.
    echo         ERROR: Build failed. Check the error messages above.
    echo         Common fix: make sure Docker Desktop is fully started.
    echo.
    pause
    exit /b 1
)
echo.
echo         Containers started.

:: ── Step 4: Pull Ollama model ─────────────────────────────────────────────────
echo.
echo  [4/5]  Downloading AI model (llama3.2, ~2 GB)...
echo         This only happens once. Future starts are instant.
echo.
docker compose exec -T ollama ollama pull llama3.2
if %errorlevel% neq 0 (
    echo         Could not pull llama3.2 — app will use Gemini as primary LLM.
    echo         You can pull it later: docker compose exec ollama ollama pull llama3.2
)

:: ── Step 5: Wait for health ───────────────────────────────────────────────────
echo.
echo  [5/5]  Waiting for app to be ready...
:wait_loop
timeout /t 3 /nobreak >nul
curl -sf http://localhost:8000/api/health >nul 2>&1
if %errorlevel% neq 0 goto wait_loop

:: ── Done ─────────────────────────────────────────────────────────────────────
echo.
echo  ============================================================
echo     Installation complete!
echo  ============================================================
echo.
echo     App URL  :  http://localhost:8000
echo     To stop  :  double-click  stop.bat
echo     To start :  double-click  start.bat
echo.
echo     NEXT STEPS inside the app:
echo       1. Go to API Keys  ^>  add Pexels + Instagram tokens
echo       2. Go to LLM Manager  ^>  test your Gemini key
echo       3. Go to Automation  ^>  click Start Automation
echo.
start http://localhost:8000
pause
