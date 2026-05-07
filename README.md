# 🌴 Palawan Creator

> AI-powered social media automation for a Filipino community creator in Puerto Princesa, Palawan.

Built end-to-end in a single session using an 8-prompt sequential architecture.
Every module was designed for a specific, non-technical end user —
a 36-year-old Filipina community activist who has never used a developer tool.

---

## What It Does

Palawan Creator automates the full Instagram content pipeline:

1. **News scoring** — fetches 6 RSS feeds, scores each article on Local Relevance,
   Pillar Fit, Engagement, and Safety (with automatic block triggers)
2. **Script writing** — 7 content pillars, each with a distinct Filipino persona
   (Manong Ronnie, Ate Cita, Kuya Jun, Nanay Mely, Guro Dante, Ate Issa, Manang Nena)
3. **Constitutional Safety Stack** — 5-gate fact-check pipeline:
   Factual Accuracy → Name Removal → Political Filter → Cultural & Safety → TTS Readability
4. **Caption generation** — exactly 25 hashtags, ≤ 220 characters, Taglish code-switching
5. **Job alert formatter** — validates job listings against 7 trusted Philippine sources
6. **TTS with word timestamps** — edge-tts (`fil-PH-BlessicaNeural`), word-boundary events
   for subtitle sync
7. **FFmpeg video assembly** — portrait 1080×1920 MP4, Pexels stock clips, subtitle burn
8. **Instagram posting** — Graph API v19.0, Reel + image post modes
9. **Voice assistant** — WebSocket + Web Speech API, Filipino intent classification,
   dispatches live pipeline runs from voice commands
10. **APScheduler automation** — PHT-timezone pillar selection with LLM + pure-Python
    fallback, missed-post recovery, 90-minute interval cadence

---

## Content Pillars

| Pillar | Persona | Posting Window (PHT) |
|--------|---------|----------------------|
| BALITA_NGAYON | Manong Ronnie | 06:00–08:59 |
| JOB_ALERT | Ate Cita | 06:00–10:59 |
| OFW_PAMILYA | Kuya Jun | 20:00–23:00 |
| LUTONG_PALAWAN | Nanay Mely | 11:00–14:00 |
| HIWAGA_KALIKASAN | Guro Dante | 14:00–17:59 |
| KALIKASAN_PALAWAN | Ate Issa | 14:00–19:59 |
| GOV_SCHEMES | Manang Nena | 09:00–19:59 |

---

## Tech Stack

| Layer | Stack |
|-------|-------|
| Backend | Python 3.12, FastAPI, SQLite (WAL mode) |
| Frontend | React 18, Vite, Tailwind CSS, React Router |
| LLM | Ollama → Gemini 2.0 Flash → OpenRouter (fallback chain) |
| TTS | edge-tts, `fil-PH-BlessicaNeural` |
| Video | FFmpeg (H.264 + AAC), Pexels API |
| Images | Pollinations.ai (no API key required) |
| Social | Instagram Graph API v19.0 |
| Infra | Docker multi-stage build, docker-compose with Ollama service |
| Security | Fernet-encrypted API key vault, password-gated niche changes |

---

## Architecture — 8-Prompt Sequential Build

The entire system was designed and implemented via 8 structured LLM prompts,
each producing a working, interconnected module:

```
Prompt 1 → Script Writer       (7 pillar characters, Taglish, TTS-safe)
Prompt 2 → Fact Checker        (5-gate Constitutional Safety Stack)
Prompt 3 → News Scorer         (4-axis scoring, automatic block triggers)
Prompt 4 → Caption Generator   (25 hashtags, 220-char limit, dedup)
Prompt 5 → Job Formatter       (7 trusted Philippine sources, flag system)
Prompt 6 → Voice Assistant     (WebSocket, Web Speech API, intent classifier)
Prompt 7 → Scheduler           (PHT-aware pillar selector, LLM + Python fallback)
Prompt 8 → Full Pipeline       (TTS→FFmpeg→Instagram, 4 run modes wired end-to-end)
```

---

## Four Pipeline Modes

```
SCHEDULED RUN:
  News Scorer → Script → Fact-Check → Caption
  → TTS + timestamps → Pexels clip → FFmpeg → Instagram Reel

JOB ALERT RUN:
  Job Formatter → Script → Fact-Check → Caption
  → Pollinations image → Instagram image post

POST NOW:
  Pillar selector → routes to SCHEDULED or JOB ALERT branch

VOICE COMMAND:
  Web Speech API → Intent classifier → dispatches pipeline as background task
```

---

## Running Locally

```bash
cp .env.example .env          # add FERNET_KEY + GEMINI_API_KEY
docker compose up --build -d
# App available at http://localhost:8000
```

---

## License

Copyright © 2025 Mailyn Prime. All Rights Reserved.
See [LICENSE](LICENSE) for details.
