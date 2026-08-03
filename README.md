# Mailyn Prime — Palawan Creator

**An end-to-end AI social media studio built for one non-technical person: a
36-year-old Filipina community activist in Puerto Princesa, Palawan, who has
never opened a developer tool in her life.**

It takes local news and turns it into finished, safety-checked, Taglish
Instagram Reels — script, voice, video, captions, hashtags and the actual post
— on a 90-minute automated cadence, driven by voice commands in Filipino.

> **This is a source-available portfolio repository.** You may read the code to
> evaluate the author's work. You may not copy, run, reuse, or build on it.
> See [LICENSE](LICENSE).

---

## Table of contents

- [What this is](#what-this-is)
- [Why it exists](#why-it-exists)
- [What it is made of](#what-it-is-made-of)
- [How it works](#how-it-works)
- [The Constitutional Safety Stack](#the-constitutional-safety-stack)
- [Repository layout](#repository-layout)
- [What is deliberately not in this repo](#what-is-deliberately-not-in-this-repo)
- [Engineering decisions worth reviewing](#engineering-decisions-worth-reviewing)
- [Status](#status)
- [Licensing and third-party credits](#licensing-and-third-party-credits)

---

## What this is

A desktop application (Electron shell + Python FastAPI backend + React
frontend) that automates a complete Instagram content pipeline:

| Stage | What happens |
| --- | --- |
| **1. Ingest** | Fetches 6 Philippine RSS feeds |
| **2. Score** | Ranks each article on Local Relevance, Pillar Fit, Engagement and Safety, with automatic block triggers |
| **3. Write** | Generates a script in one of 7 content pillars, each with its own distinct Filipino persona |
| **4. Verify** | Runs the 5-gate Constitutional Safety Stack (see below) |
| **5. Narrate** | `edge-tts` with `fil-PH-BlessicaNeural`, emitting word-boundary events so subtitles sync to the syllable |
| **6. Assemble** | FFmpeg builds a portrait 1080×1920 MP4 over Pexels stock footage with burned-in subtitles |
| **7. Caption** | Exactly 25 hashtags, ≤220 characters, Taglish code-switching |
| **8. Publish** | Instagram Graph API v19.0 — Reel and image-post modes |
| **9. Schedule** | APScheduler on Philippine time, with missed-post recovery |
| **10. Voice** | WebSocket + Web Speech API; Filipino intent classification dispatches live pipeline runs by voice |

There is also a **job-alert formatter** that validates listings against 7
trusted Philippine sources before they are ever posted.

## Why it exists

Most "AI content tools" assume a technically confident operator with a credit
card and an English-first audience. The target user here is none of those
things. That single constraint drove every architectural decision:

- **Nothing may require a terminal.** Hence the Electron desktop shell and a
  one-click installer, not a `docker compose up`.
- **Nothing may silently publish something wrong.** A community activist's
  credibility is the product. Hence a five-gate safety pipeline that fails
  closed, not an LLM call and a hope.
- **Nothing may sound machine-translated.** Hence seven separate personas with
  their own registers, and Taglish code-switching rather than formal Tagalog.
- **Nothing may cost a subscription.** Local TTS, free-tier stock footage, and
  free-tier LLM routing.

## What it is made of

**Desktop shell** — Electron, `electron-builder` (NSIS installer), `electron-log`,
`electron-updater`

**Backend** — Python, FastAPI, Uvicorn, APScheduler, PyInstaller (frozen
`backend_server.spec`), WebSockets

**Frontend** — React, bundled and served inside the Electron renderer

**Media** — FFmpeg for scene assembly and subtitle burn-in; Pillow for image
cards; `edge-tts` for narration

**Integrations** — Instagram Graph API v19.0, Pexels stock video API, RSS feeds

**Testing** — pytest (`pytest.ini`, `tests/`)

**i18n** — `locales/` for interface strings

## How it works

```
RSS feeds ──▶ news scorer ──▶ pillar + persona selection
                                      │
                                      ▼
                            script generation (LLM)
                                      │
                                      ▼
                   ┌──── Constitutional Safety Stack (5 gates) ────┐
                   │  fails closed — a blocked script is discarded │
                   └──────────────────────┬────────────────────────┘
                                          ▼
                       edge-tts narration + word timestamps
                                          │
                        ┌─────────────────┴─────────────────┐
                        ▼                                   ▼
              FFmpeg video assembly              caption + 25 hashtags
              (1080×1920, Pexels b-roll,
               synced burned-in subtitles)
                        │                                   │
                        └─────────────────┬─────────────────┘
                                          ▼
                            Instagram Graph API v19.0
                                          ▲
                                          │
              APScheduler (PHT) ──────────┘        Voice assistant
              90-min cadence,                      (WebSocket + Web Speech,
              missed-post recovery                  Filipino intent classifier)
```

## The Constitutional Safety Stack

The part most worth reviewing. Every generated script passes five sequential
gates before it can reach the assembly stage, and any gate can reject outright:

1. **Factual Accuracy** — claims are checked back against the source article
2. **Name Removal** — strips private individuals' names to avoid naming victims
   or the accused
3. **Political Filter** — blocks partisan framing; this user's standing depends
   on being seen as non-aligned
4. **Cultural & Safety** — catches locally offensive framing that a generic
   English safety filter does not model
5. **TTS Readability** — rejects text that will mis-pronounce or run out of
   breath in Filipino narration

The ordering is deliberate: cheap deterministic rejections run before expensive
model calls.

## Repository layout

```
├── backend/            FastAPI application, pipeline modules, safety gates
│   └── modules/
│       ├── llm/        Model routing (Gemini, Groq) and prompt templates
│       ├── news/       RSS aggregation, scoring, research
│       ├── video/      Studio pipeline and FFmpeg assembly
│       └── accounts/   Multi-account management
├── frontend/           React renderer UI
├── electron/           Desktop shell, IPC, updater
├── scripts/            Build and packaging helpers
├── tests/              pytest suite
├── locales/            Interface translations
├── installer-assets/   NSIS installer branding
├── backend_server.py   Backend entrypoint
└── requirements.txt    Python dependencies
```

## What is deliberately not in this repo

Source only. Excluded via [.gitignore](.gitignore):

| Excluded | Why |
| --- | --- |
| `Palawan Creator.exe`, `*.dll`, `*.pak`, `app.asar`, Electron runtime binaries | Build artifacts, 169 MB, and not mine to redistribute |
| `ffmpeg.exe` | **FFmpeg is GPL/LGPL-licensed.** Redistributing it inside an All-Rights-Reserved repository would violate its license. Install it yourself. |
| `data/media/**` (generated videos) | Hundreds of MB of pipeline output |
| `data/fernet.key`, `data/niche_lock.key`, `.env` | Live secrets |
| `data/db.sqlite` | Operational data |

This is why the repo is small and readable rather than a 2.7 GB download.

## Engineering decisions worth reviewing

- **Fail-closed safety, not best-effort.** A rejected script produces no post at
  all. Silence is an acceptable outcome; a defamatory Reel is not.
- **Word-boundary subtitle sync.** `edge-tts` word-boundary events are captured
  during synthesis, so subtitles are timed from the actual audio rather than
  estimated from character counts.
- **Frozen Python backend.** PyInstaller packages the FastAPI server into the
  Electron distribution so the end user never installs Python.
- **LLM with pure-Python fallback.** Scheduled pillar selection degrades to a
  deterministic algorithm when no model is reachable — the schedule never stalls
  because an API is down.
- **Sibling reuse.** This codebase solved LLM scripting, TTS narration, FFmpeg
  assembly and image-card composition well enough that two later projects
  ([Auto YouTube Studio](https://github.com/sapienoidscontact/auto-youtube-studio)
  and [LinkedIn Copilot](https://github.com/sapienoidscontact/linkedin-copilot))
  were scaffolded from it and re-targeted to different platforms.

## Status

Feature-complete and packaged as a Windows installer. Built for a single named
end user rather than as a multi-tenant product.

## Licensing and third-party credits

This project is **proprietary — All Rights Reserved**. See [LICENSE](LICENSE).

It depends on third-party software that remains under its own license,
including FFmpeg (GPL/LGPL), Electron (MIT), FastAPI (MIT), React (MIT) and
`edge-tts` (GPL-3.0). Those licenses cover those components only and grant no
rights in this Work. None of their binaries are redistributed here.

Contact: **aidevloping@gmail.com**
