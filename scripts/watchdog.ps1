$ErrorActionPreference = "SilentlyContinue"

# Check if backend is alive; restart app if not
try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:8765/api/health" `
        -TimeoutSec 3 -UseBasicParsing -ErrorAction Stop
    if ($r.StatusCode -eq 200) { exit 0 }
} catch {}

# Backend not responding — launch the app
$vbs = Join-Path $PSScriptRoot "dev-launch.vbs"
if (Test-Path $vbs) {
    Start-Process -FilePath "wscript.exe" -ArgumentList "`"$vbs`"" -WindowStyle Hidden
}
