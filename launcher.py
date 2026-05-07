"""
Entry point for PalawanCreator.exe (PyInstaller bundle).
Handles data directory, FERNET_KEY, server startup, and system tray.
"""
import os
import sys
import socket
import threading
import time
import webbrowser
from pathlib import Path

# ── Frozen detection ──────────────────────────────────────────────────────────
FROZEN     = getattr(sys, 'frozen', False)
BUNDLE_DIR = Path(sys._MEIPASS) if FROZEN else Path(__file__).parent

# ── Persistent data in %APPDATA%/PalawanCreator ───────────────────────────────
APP_DATA = Path(os.environ.get('APPDATA', Path.home())) / 'PalawanCreator'
DATA_DIR = APP_DATA / 'data'
(DATA_DIR / 'media').mkdir(parents=True, exist_ok=True)
(DATA_DIR / 'media' / 'audio').mkdir(parents=True, exist_ok=True)
(DATA_DIR / 'media' / 'images').mkdir(parents=True, exist_ok=True)
(DATA_DIR / 'media' / 'videos').mkdir(parents=True, exist_ok=True)

os.environ['PALAWAN_DATA_DIR']   = str(DATA_DIR)
os.environ['PALAWAN_BUNDLE_DIR'] = str(BUNDLE_DIR)

# ── Add bundled FFmpeg to PATH ────────────────────────────────────────────────
if (BUNDLE_DIR / 'ffmpeg.exe').exists():
    os.environ['PATH'] = str(BUNDLE_DIR) + os.pathsep + os.environ.get('PATH', '')

# ── FERNET_KEY — generate once, persist forever ───────────────────────────────
key_file = APP_DATA / 'fernet.key'
if key_file.exists():
    os.environ['FERNET_KEY'] = key_file.read_text().strip()
else:
    from cryptography.fernet import Fernet
    key = Fernet.generate_key().decode()
    key_file.write_text(key)
    os.environ['FERNET_KEY'] = key

# ── Import app (after env vars are set) ───────────────────────────────────────
if FROZEN:
    sys.path.insert(0, str(BUNDLE_DIR))

from backend.main import app  # noqa: E402
import uvicorn                # noqa: E402


# ── Server ────────────────────────────────────────────────────────────────────
def _run_server():
    uvicorn.run(app, host='127.0.0.1', port=8000, log_level='error')


def _wait_for_server(timeout=30) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.create_connection(('127.0.0.1', 8000), timeout=1):
                return True
        except (ConnectionRefusedError, OSError):
            time.sleep(0.3)
    return False


threading.Thread(target=_run_server, daemon=True).start()

if not _wait_for_server():
    import tkinter as tk
    from tkinter import messagebox
    root = tk.Tk(); root.withdraw()
    messagebox.showerror('Palawan Creator', 'Server failed to start. Please try again.')
    sys.exit(1)

webbrowser.open('http://localhost:8000')

# ── System tray ───────────────────────────────────────────────────────────────
try:
    import pystray
    from PIL import Image

    _icon_path = BUNDLE_DIR / 'frontend' / 'public' / 'favicon.jpg'
    _image = Image.open(str(_icon_path)).convert('RGBA').resize((64, 64)) \
             if _icon_path.exists() \
             else Image.new('RGBA', (64, 64), '#10b981')

    _menu = pystray.Menu(
        pystray.MenuItem('Open Palawan Creator',
                         lambda icon, item: webbrowser.open('http://localhost:8000'),
                         default=True),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('Quit', lambda icon, item: (icon.stop(), os._exit(0))),
    )

    pystray.Icon('PalawanCreator', _image, 'Palawan Creator — Running', _menu).run()

except Exception:
    # Tray unavailable — keep the server alive
    threading.Event().wait()
