@echo off
title Palawan Creator — Stopping
color 0C

echo.
echo  ============================================================
echo     PALAWAN CREATOR  ^|  Stopping
echo  ============================================================
echo.

echo  Stopping containers...
docker compose down

echo.
echo  All containers stopped.
echo  Run start.bat to start again.
echo.
pause
