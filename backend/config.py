import os
from pathlib import Path

BASE_DIR = Path(__file__).parent.parent

# When running as PalawanCreator.exe, launcher.py sets PALAWAN_DATA_DIR
# to %APPDATA%/PalawanCreator/data so user data survives app updates.
_data_override = os.environ.get('PALAWAN_DATA_DIR', '')
DATA_DIR  = Path(_data_override) if _data_override else BASE_DIR / 'data'

MEDIA_DIR = DATA_DIR / 'media'
LOGS_DIR  = DATA_DIR / 'logs'
CLIPS_DIR = DATA_DIR / 'clips'

DEFAULT_NICHE = "Palawan community, environment, OFW, local news, food, government services"

NICHE_LOCK_PASSWORD = "7222"

TTS_VOICE = "fil-PH-BlessicaNeural"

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
