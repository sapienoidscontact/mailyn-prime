"""
Palawan Creator — FastAPI backend server.
Spawned by Electron as a child process. No browser, no tray — pure server.
"""
import multiprocessing
multiprocessing.freeze_support()

import os
import sys
from pathlib import Path

FROZEN     = getattr(sys, 'frozen', False)
BUNDLE_DIR = Path(sys._MEIPASS) if FROZEN else Path(__file__).parent

PORT     = int(os.environ.get('PALAWAN_PORT', 8765))
DATA_DIR = Path(os.environ.get('PALAWAN_DATA_DIR',
               Path.home() / 'AppData' / 'Roaming' / 'PalawanCreator' / 'data'))

for _d in [
    DATA_DIR / 'media' / 'audio',
    DATA_DIR / 'media' / 'images',
    DATA_DIR / 'media' / 'videos',
    DATA_DIR / 'media' / 'final',
]:
    _d.mkdir(parents=True, exist_ok=True)

os.environ['PALAWAN_DATA_DIR']   = str(DATA_DIR)
os.environ['PALAWAN_BUNDLE_DIR'] = str(BUNDLE_DIR)

# FFmpeg
_ffmpeg = BUNDLE_DIR / 'ffmpeg.exe'
if _ffmpeg.exists():
    os.environ['PATH'] = str(BUNDLE_DIR) + os.pathsep + os.environ.get('PATH', '')

# Fernet key — stored one level above DATA_DIR
_key_file = DATA_DIR.parent / 'fernet.key'
try:
    if _key_file.exists():
        os.environ['FERNET_KEY'] = _key_file.read_text().strip()
    else:
        from cryptography.fernet import Fernet
        key = Fernet.generate_key().decode()
        _key_file.write_text(key)
        os.environ['FERNET_KEY'] = key
except Exception as e:
    print(f"WARN: Could not set up Fernet key: {e}", flush=True)

if FROZEN:
    sys.path.insert(0, str(BUNDLE_DIR))

try:
    from backend.main import app
    import uvicorn
    print(f"READY: port={PORT}", flush=True)
    uvicorn.run(app, host='127.0.0.1', port=PORT, log_config=None, access_log=False)
except Exception as e:
    print(f"FATAL: {e}", flush=True)
    sys.exit(1)
