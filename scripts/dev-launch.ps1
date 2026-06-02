$ErrorActionPreference = "SilentlyContinue"

# Clear VS Code env vars that break Electron in dev mode
$env:ELECTRON_RUN_AS_NODE = ""
$env:ELECTRON_NO_ASAR     = ""
$env:PALAWAN_DEV          = "1"

$root   = Split-Path $PSScriptRoot -Parent
$logDir = "$env:TEMP\PalawanCreator"
New-Item -ItemType Directory -Path $logDir -Force | Out-Null

# ── Kill any stale Electron and dev-server processes ─────────────────────
# Kill existing Electron (Single Instance Lock would hand focus to stale blank window)
Get-Process -Name "electron" -ErrorAction SilentlyContinue |
    Stop-Process -Force -ErrorAction SilentlyContinue
# Kill processes on dev ports (uvicorn, Vite)
foreach ($port in @(8765, 5173, 5174, 5175)) {
    Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue |
        ForEach-Object {
            $p = $_.OwningProcess
            if ($p -gt 4) { Stop-Process -Id $p -Force -ErrorAction SilentlyContinue }
        }
}
Start-Sleep -Milliseconds 400

# ── Start backend: uvicorn --reload (hot-reloads on every .py save) ───────
# Uses cmd /c so AppX Python aliases are resolved correctly
# (Start-Process "python" fails silently when launched from WScript context)
Start-Process -FilePath "cmd" `
    -ArgumentList "/c python -m uvicorn backend.main:app --reload --port 8765 --host 127.0.0.1" `
    -WorkingDirectory $root `
    -WindowStyle Hidden `
    -RedirectStandardOutput "$logDir\backend.log" `
    -RedirectStandardError  "$logDir\backend-err.log"

# ── Start Vite frontend dev server (hot-reloads on every .jsx/.ts save) ───
Start-Process -FilePath "cmd" `
    -ArgumentList "/c npm run dev" `
    -WorkingDirectory "$root\frontend" `
    -WindowStyle Hidden `
    -RedirectStandardOutput "$logDir\vite.log" `
    -RedirectStandardError  "$logDir\vite-err.log"

# ── Wait for backend /api/health (up to 45 s) ─────────────────────────────
$deadline = (Get-Date).AddSeconds(45)
do {
    Start-Sleep -Milliseconds 700
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:8765/api/health" `
            -TimeoutSec 1 -UseBasicParsing -ErrorAction Stop
        if ($r.StatusCode -eq 200) { break }
    } catch {}
} while ((Get-Date) -lt $deadline)

# ── Wait for Vite (port 5173, up to 35 s) ────────────────────────────────
$deadline = (Get-Date).AddSeconds(35)
do {
    Start-Sleep -Milliseconds 700
    $conn = Get-NetTCPConnection -LocalPort 5173 -State Listen -ErrorAction SilentlyContinue
} while (-not $conn -and (Get-Date) -lt $deadline)

Start-Sleep -Milliseconds 500

# ── Launch Electron in dev mode ────────────────────────────────────────────
# Electron reads PALAWAN_DEV=1 → loads Vite on :5173, enables DevTools hotkeys
Set-Location $root
node "$root\scripts\launch-electron-dev.js"
