"""
PalawanCreator.exe entry point.
"""
import multiprocessing
multiprocessing.freeze_support()  # must be first — required for PyInstaller on Windows

import os
import sys
import socket
import threading
import time
import webbrowser
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────────
FROZEN     = getattr(sys, 'frozen', False)
BUNDLE_DIR = Path(sys._MEIPASS) if FROZEN else Path(__file__).parent

APP_DATA = Path(os.environ.get('APPDATA', Path.home())) / 'PalawanCreator'
DATA_DIR = APP_DATA / 'data'

for _d in [
    DATA_DIR / 'media' / 'audio',
    DATA_DIR / 'media' / 'images',
    DATA_DIR / 'media' / 'videos',
    DATA_DIR / 'media' / 'final',
]:
    _d.mkdir(parents=True, exist_ok=True)

os.environ['PALAWAN_DATA_DIR']   = str(DATA_DIR)
os.environ['PALAWAN_BUNDLE_DIR'] = str(BUNDLE_DIR)

# ── Log file — always write startup log so errors are visible ─────────────────
LOG_FILE = APP_DATA / 'startup.log'


def log(msg: str):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write(line + '\n')
    except Exception:
        pass


def fatal(msg: str):
    log(f"FATAL: {msg}")
    import ctypes
    ctypes.windll.user32.MessageBoxW(
        0,
        f"{msg}\n\nSee log: {LOG_FILE}",
        "Palawan Creator — Error",
        0x10,  # MB_ICONERROR
    )
    sys.exit(1)


# Clear old log on fresh start
try:
    LOG_FILE.write_text(f"Palawan Creator startup — {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
except Exception:
    pass

log(f"BUNDLE_DIR = {BUNDLE_DIR}")
log(f"DATA_DIR   = {DATA_DIR}")
log(f"FROZEN     = {FROZEN}")

# ── FFmpeg ────────────────────────────────────────────────────────────────────
_ffmpeg = BUNDLE_DIR / 'ffmpeg.exe'
if _ffmpeg.exists():
    os.environ['PATH'] = str(BUNDLE_DIR) + os.pathsep + os.environ.get('PATH', '')
    log("FFmpeg found in bundle.")
else:
    log("WARNING: ffmpeg.exe not in bundle — video assembly will fail.")

# ── FERNET_KEY ────────────────────────────────────────────────────────────────
key_file = APP_DATA / 'fernet.key'
try:
    if key_file.exists():
        os.environ['FERNET_KEY'] = key_file.read_text().strip()
        log("FERNET_KEY loaded from file.")
    else:
        from cryptography.fernet import Fernet
        key = Fernet.generate_key().decode()
        key_file.write_text(key)
        os.environ['FERNET_KEY'] = key
        log("FERNET_KEY generated and saved.")
except Exception as e:
    fatal(f"Could not set up encryption key: {e}")

# ── Import backend ────────────────────────────────────────────────────────────
try:
    if FROZEN:
        sys.path.insert(0, str(BUNDLE_DIR))
    log("Importing backend...")
    from backend.main import app
    log("Backend imported OK.")
except Exception as e:
    fatal(f"Backend import failed: {e}")

try:
    import uvicorn
    log("uvicorn imported OK.")
except Exception as e:
    fatal(f"uvicorn import failed: {e}")

# ── Start server ──────────────────────────────────────────────────────────────
def _run_server():
    try:
        uvicorn.run(
            app,
            host='127.0.0.1',
            port=8000,
            log_config=None,   # disable uvicorn's dictConfig — it breaks when frozen
            access_log=False,
        )
    except Exception as e:
        log(f"Server crashed: {e}")


def _wait_for_server(timeout=30) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(('127.0.0.1', 8000), timeout=1):
                return True
        except (ConnectionRefusedError, OSError):
            time.sleep(0.4)
    return False


log("Starting server thread...")
threading.Thread(target=_run_server, daemon=True).start()

log("Waiting for server...")
if not _wait_for_server(timeout=30):
    fatal("Server did not start within 30 seconds. Check startup.log for details.")

log("Server ready. Opening browser.")
webbrowser.open('http://localhost:8000')

# ── System tray ───────────────────────────────────────────────────────────────
try:
    import pystray
    from PIL import Image

    log("Starting system tray...")
    _icon_path = BUNDLE_DIR / 'frontend' / 'public' / 'favicon.jpg'
    _img = Image.open(str(_icon_path)).convert('RGBA').resize((64, 64)) \
           if _icon_path.exists() \
           else Image.new('RGBA', (64, 64), '#10b981')

    _menu = pystray.Menu(
        pystray.MenuItem(
            'Open Palawan Creator',
            lambda icon, item: webbrowser.open('http://localhost:8000'),
            default=True,
        ),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('Quit', lambda icon, item: (icon.stop(), os._exit(0))),
    )
    pystray.Icon('PalawanCreator', _img, 'Palawan Creator', _menu).run()

except Exception as e:
    log(f"Tray failed ({e}) — keeping server alive.")
    threading.Event().wait()
