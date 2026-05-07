import sqlite3
from pathlib import Path
from backend.config import DATA_DIR

DB_PATH = DATA_DIR / "db.sqlite"


def get_connection() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    conn = get_connection()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS tasks (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            pillar      TEXT NOT NULL,
            topic       TEXT,
            status      TEXT CHECK(status IN ('pending','running','done','failed'))
                        DEFAULT 'pending',
            result_json TEXT,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS api_keys (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            provider      TEXT UNIQUE NOT NULL,
            encrypted_key TEXT NOT NULL,
            created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS niches (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT NOT NULL,
            description TEXT,
            is_active   INTEGER DEFAULT 1,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS post_log (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            task_id       INTEGER REFERENCES tasks(id),
            pillar        TEXT,
            platform      TEXT,
            status        TEXT,
            scheduled_at  TIMESTAMP,
            posted_at     TIMESTAMP,
            error_message TEXT
        );

        CREATE TABLE IF NOT EXISTS voice_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            transcript  TEXT,
            intent      TEXT,
            response    TEXT,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS settings (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
    """)
    conn.commit()
    conn.close()
