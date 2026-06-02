@echo off
setlocal EnableDelayedExpansion

:: ─── Palawan Creator — dev launcher ─────────────────────────────────
:: Runs backend (uvicorn) + frontend (Vite) + Electron.
:: CMD started from a shortcut has the full user PATH (AppX Python works here).
:: ────────────────────────────────────────────────────────────────────

set "ROOT=%~dp0.."
set "LOGDIR=%TEMP%\PalawanCreator"
if not exist "%LOGDIR%" mkdir "%LOGDIR%"

:: Clear Electron/Node env vars that break the app
set "ELECTRON_RUN_AS_NODE="
set "ELECTRON_NO_ASAR="
set "PALAWAN_DEV=1"

echo [Palawan Creator] Starting...

:: ─── Kill stale Electron + dev servers ────────────────────────────────
taskkill /F /IM electron.exe >nul 2>&1
for %%P in (8765 5173 5174 5175) do (
    for /f "tokens=5" %%i in ('netstat -ano 2^>nul ^| findstr ":%%P "') do (
        if %%i GTR 4 taskkill /F /PID %%i >nul 2>&1
    )
)

:: ─── Start backend ────────────────────────────────────────────────────
echo [1/3] Starting Python backend...
start /b "" python -m uvicorn backend.main:app --reload --port 8765 --host 127.0.0.1 > "%LOGDIR%\backend.log" 2> "%LOGDIR%\backend-err.log"
if errorlevel 1 (
    echo [ERROR] Python not found. Install Python 3.11+ from python.org
    pause
    exit /b 1
)

:: ─── Wait for backend health ──────────────────────────────────────────
echo [1/3] Waiting for backend...
set "READY=0"
for /l %%i in (1,1,40) do (
    if "!READY!"=="0" (
        ping -n 2 127.0.0.1 >nul 2>&1
        curl -s --max-time 1 http://127.0.0.1:8765/api/health >nul 2>&1
        if not errorlevel 1 set "READY=1"
    )
)
if "!READY!"=="0" (
    echo [WARN] Backend slow to start — check %LOGDIR%\backend-err.log
)

:: ─── Start Vite frontend ──────────────────────────────────────────────
echo [2/3] Starting Vite frontend...
pushd "%ROOT%\frontend"
start /b "" cmd /c "npm run dev > %LOGDIR%\vite.log 2> %LOGDIR%\vite-err.log"
popd

:: Wait for Vite (port 5173)
set "VITE=0"
for /l %%i in (1,1,25) do (
    if "!VITE!"=="0" (
        ping -n 2 127.0.0.1 >nul 2>&1
        curl -s --max-time 1 http://127.0.0.1:5173 >nul 2>&1
        if not errorlevel 1 set "VITE=1"
    )
)

:: ─── Launch Electron ──────────────────────────────────────────────────
echo [3/3] Launching Electron...
pushd "%ROOT%"
node scripts\launch-electron-dev.js
popd

endlocal
