@echo off
setlocal EnableDelayedExpansion
title Palawan Creator — Build EXE
color 0B

echo.
echo  ============================================================
echo     PALAWAN CREATOR  ^|  Building EXE
echo     (Developer tool — run this to create PalawanCreator.exe)
echo  ============================================================
echo.

:: ── Step 1: Python ────────────────────────────────────────────────────────────
echo  [1/6]  Checking Python...
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  ERROR: Python not found.
    echo  Install Python 3.12 from https://python.org
    pause & exit /b 1
)
for /f "tokens=*" %%v in ('python --version') do echo         %%v

:: ── Step 2: Node.js ───────────────────────────────────────────────────────────
echo.
echo  [2/6]  Checking Node.js...
node --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  ERROR: Node.js not found.
    echo  Install from https://nodejs.org
    pause & exit /b 1
)
for /f "tokens=*" %%v in ('node --version') do echo         Node %%v

:: ── Step 3: Python dependencies ──────────────────────────────────────────────
echo.
echo  [3/6]  Installing Python dependencies...
pip install -r requirements.txt pyinstaller pystray
if %errorlevel% neq 0 (
    echo  ERROR: pip install failed.
    pause & exit /b 1
)
echo         Done.

:: ── Step 4: React frontend build ─────────────────────────────────────────────
echo.
echo  [4/6]  Building React frontend...
cd frontend
call npm install --silent
call npm run build
cd ..
if not exist "frontend\dist\index.html" (
    echo  ERROR: React build failed. Check frontend/ for errors.
    pause & exit /b 1
)
echo         Frontend built ^(frontend\dist\^).

:: ── Step 5: FFmpeg ────────────────────────────────────────────────────────────
echo.
echo  [5/6]  Checking FFmpeg...
if not exist "ffmpeg.exe" (
    echo         Downloading FFmpeg for Windows...
    powershell -Command ^
        "Invoke-WebRequest -Uri 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile '%TEMP%\ffmpeg.zip' -UseBasicParsing"
    if %errorlevel% neq 0 (
        echo  ERROR: FFmpeg download failed. Check your internet connection.
        pause & exit /b 1
    )
    powershell -Command "Expand-Archive -Path '%TEMP%\ffmpeg.zip' -DestinationPath '%TEMP%\ffmpeg_out' -Force"
    powershell -Command ^
        "Get-ChildItem '%TEMP%\ffmpeg_out' -Recurse -Filter 'ffmpeg.exe' | Select-Object -First 1 | Copy-Item -Destination '.'"
    del /f /q "%TEMP%\ffmpeg.zip" >nul 2>&1
    echo         FFmpeg ready.
) else (
    echo         FFmpeg already present.
)

:: ── Step 6: PyInstaller ───────────────────────────────────────────────────────
echo.
echo  [6/6]  Building PalawanCreator.exe...
echo         This takes 3-8 minutes. Please wait.
echo.
pyinstaller palawan_creator.spec --clean --noconfirm
if %errorlevel% neq 0 (
    echo.
    echo  ERROR: PyInstaller build failed. See errors above.
    pause & exit /b 1
)

:: ── Done ──────────────────────────────────────────────────────────────────────
echo.
echo  ============================================================
echo   Build complete!
echo.
echo   Output file:  dist\PalawanCreator.exe
echo   Size:         ~200-300 MB
echo  ============================================================
echo.
echo  Share dist\PalawanCreator.exe with users.
echo  They just double-click it — no Docker, no Python needed.
echo.
if exist "dist\PalawanCreator.exe" (
    explorer dist
)
pause
