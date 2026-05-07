import os
from pathlib import Path

BASE_DIR  = Path(__file__).parent.parent
DATA_DIR  = BASE_DIR / "data"
MEDIA_DIR = DATA_DIR / "media"
LOGS_DIR  = DATA_DIR / "logs"
CLIPS_DIR = DATA_DIR / "clips"

DEFAULT_NICHE = "Palawan community, environment, OFW, local news, food, government services"

NICHE_LOCK_PASSWORD = "7222"

TTS_VOICE = "fil-PH-BlessicaNeural"

OLLAMA_BASE_URL = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL    = os.environ.get("OLLAMA_MODEL", "llama3.2")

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
