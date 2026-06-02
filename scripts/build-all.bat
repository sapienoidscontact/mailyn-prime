@echo off
setlocal
cd /d "%~dp0\.."

echo.
echo ============================================================
echo  Palawan Creator — Full Build
echo  Pass "publish" as argument to push to GitHub Releases:
echo    scripts\build-all.bat publish
echo ============================================================
echo.

echo [1/5] Generating icon...
python scripts\make-icon.py || goto :err

echo.
echo [2/5] Building React frontend...
cd frontend
call npm install --silent
call npm run build || goto :err_frontend
cd ..

echo.
echo [3/5] Building Python backend server (PyInstaller)...
python -m PyInstaller backend_server.spec --noconfirm || goto :err

echo.
echo [4/5] Copying backend-server.exe to resources\...
if not exist resources mkdir resources
copy /Y dist\backend-server.exe resources\backend-server.exe || goto :err

echo.
echo [5/5] Installing Electron dependencies...
call npm install --silent || goto :err

echo.
if "%1"=="publish" (
  echo [6/5] Building + Publishing to GitHub Releases...
  echo       GH_TOKEN must be set in your environment.
  call npx electron-builder --win --x64 --publish always || goto :err
  echo.
  echo ============================================================
  echo  PUBLISHED
  echo  Users will be notified of the update automatically.
  echo ============================================================
) else (
  echo [6/5] Building installer ^(local only^)...
  call npx electron-builder --win --x64 || goto :err
  echo.
  echo ============================================================
  echo  BUILD COMPLETE
  echo  Installer:  C:\PalawanBuild\PalawanCreator-Setup-1.0.0.exe
  echo  Portable:   C:\PalawanBuild\PalawanCreator-Setup-1.0.0.exe
  echo.
  echo  To publish an update so existing users get notified:
  echo    1. Bump "version" in package.json (e.g. 1.0.1)
  echo    2. Set GH_TOKEN=your_github_token
  echo    3. Run: scripts\build-all.bat publish
  echo ============================================================
)
goto :end

:err_frontend
cd ..
:err
echo.
echo BUILD FAILED — see error above.
exit /b 1

:end
