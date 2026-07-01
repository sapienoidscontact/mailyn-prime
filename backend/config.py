import os
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent

# When running as PalawanCreator.exe, launcher.py sets PALAWAN_DATA_DIR
# to %APPDATA%/PalawanCreator/data so user data survives app updates.
_data_override = os.environ.get('PALAWAN_DATA_DIR', '')
DATA_DIR  = Path(_data_override) if _data_override else BASE_DIR / 'data'

# Auto-provision Fernet key for dev mode (the exe handles this in backend_server.py)
#
# Canonical location: DATA_DIR / 'fernet.key'
#   Dev:  palawan-creator/data/fernet.key  ← inside data/ which is gitignored
#   Prod: %APPDATA%/PalawanCreator/data/fernet.key  ← outside repo entirely
#
# Previously the key was written to DATA_DIR.parent (project root in dev mode).
# A one-time migration moves it to the correct location on first run.
if not os.environ.get('FERNET_KEY'):
    _key_file     = DATA_DIR / 'fernet.key'           # new canonical location
    _key_file_old = DATA_DIR.parent / 'fernet.key'    # old (project-root) location
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)

        # ── One-time migration: move key out of the project root ──────────────
        if not _key_file.exists() and _key_file_old.exists():
            import shutil as _shutil_key
            _shutil_key.move(str(_key_file_old), str(_key_file))

        if _key_file.exists():
            os.environ['FERNET_KEY'] = _key_file.read_text().strip()
        else:
            from cryptography.fernet import Fernet
            _key = Fernet.generate_key().decode()
            _key_file.write_text(_key)
            os.environ['FERNET_KEY'] = _key
    except Exception:
        pass

MEDIA_DIR = DATA_DIR / 'media'
LOGS_DIR  = DATA_DIR / 'logs'
CLIPS_DIR = DATA_DIR / 'clips'

DEFAULT_NICHE = ""

# Niche-lock password — guards PUT /api/niche against accidental changes.
# If the caller provides NICHE_LOCK_PASSWORD via env var, use it.
# Otherwise auto-generate a random 32-char token on first run and persist it
# to DATA_DIR/niche_lock.key (same pattern as FERNET_KEY).
# Never ships with a published default — the old "7222" default is gone.
def _load_niche_password() -> str:
    explicit = os.environ.get("NICHE_LOCK_PASSWORD", "")
    if explicit:
        return explicit
    _pw_file = DATA_DIR / "niche_lock.key"
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        if _pw_file.exists():
            pw = _pw_file.read_text().strip()
            if pw:
                return pw
        import secrets as _secrets
        pw = _secrets.token_urlsafe(24)
        _pw_file.write_text(pw)
        return pw
    except Exception:
        import secrets as _secrets
        return _secrets.token_urlsafe(24)

NICHE_LOCK_PASSWORD = _load_niche_password()

TTS_VOICE = "en-US-JennyNeural"

# Public URL for Instagram media uploads (must be accessible from Instagram servers)
# Example: "https://yourdomain.com" or an ngrok tunnel URL
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")

PILLARS = [
    "BALITA_NGAYON",
    "JOB_ALERT",
    "OFW_PAMILYA",
    "LUTONG_PALAWAN",
    "HIWAGA_KALIKASAN",
    "KALIKASAN_PALAWAN",
    "GOV_SCHEMES",
]

PILLAR_CHARACTERS = {
    "BALITA_NGAYON":     "Manong Ronnie",
    "JOB_ALERT":         "Ate Cita",
    "OFW_PAMILYA":       "Kuya Jun",
    "LUTONG_PALAWAN":    "Nanay Mely",
    "HIWAGA_KALIKASAN":  "Guro Dante",
    "KALIKASAN_PALAWAN": "Ate Issa",
    "GOV_SCHEMES":       "Manang Nena",
}
