import logging
import sqlite3
from pathlib import Path
from backend.config import DATA_DIR

logger = logging.getLogger(__name__)

DB_PATH = DATA_DIR / "db.sqlite"

# ── Shared connection pool ─────────────────────────────────────────────────────
# Opening a fresh sqlite3.connect() on every query is wasteful: it reopens the
# file and re-sends the WAL PRAGMA on every call (47 call sites across 17 files).
#
# Strategy: one process-level connection for the lifetime of the FastAPI process.
# check_same_thread=False is safe because:
#   • FastAPI runs on a single asyncio thread by default
#   • All SQLite calls in this codebase are synchronous — no concurrent writers
#   • SQLite WAL mode serialises any concurrent writes automatically
#
# Callers still call conn.close() — _SharedConnection intercepts that call as a
# no-op so the shared handle stays alive.  Use close_db() for a real shutdown.
# ──────────────────────────────────────────────────────────────────────────────

_conn: sqlite3.Connection | None = None


class _SharedConnection:
    """
    Thin proxy around sqlite3.Connection that makes close() a no-op.
    Every other method and attribute is forwarded transparently to the real
    connection, so callers need zero changes.
    """
    __slots__ = ("_real",)

    def __init__(self, real: sqlite3.Connection) -> None:
        object.__setattr__(self, "_real", real)

    # ── Intercept close ───────────────────────────────────────────────────────
    def close(self) -> None:
        """No-op — the shared connection stays alive across calls."""

    # ── Forward everything else to the real connection ────────────────────────
    def __getattr__(self, name: str):
        return getattr(object.__getattribute__(self, "_real"), name)

    def __setattr__(self, name: str, value) -> None:
        setattr(object.__getattribute__(self, "_real"), name, value)

    # Context-manager support (``with get_connection() as conn:``)
    def __enter__(self):
        return self

    def __exit__(self, *_) -> None:
        pass  # no-op close


def _open_connection() -> sqlite3.Connection:
    """Open and configure a fresh SQLite connection."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    # WAL gives better concurrency between readers and the single writer.
    conn.execute("PRAGMA journal_mode=WAL")
    # NORMAL is safe with WAL and 2-4× faster than FULL.
    conn.execute("PRAGMA synchronous=NORMAL")
    # Retry for up to 5 s when another process holds the write lock.
    conn.execute("PRAGMA busy_timeout=5000")
    # Enforce FK constraints (SQLite disables them by default).
    conn.execute("PRAGMA foreign_keys=ON")
    logger.debug("database: opened shared SQLite connection → %s", DB_PATH)
    return conn


def get_connection() -> _SharedConnection:
    """
    Return the shared SQLite connection (creates it on first call).
    The returned proxy intercepts close() as a no-op — the connection is
    reused for the lifetime of the process.
    """
    global _conn
    if _conn is None:
        _conn = _open_connection()
    return _SharedConnection(_conn)


def close_db() -> None:
    """
    Cleanly close the shared connection.
    Call this at process shutdown or in test teardown — not between queries.
    """
    global _conn
    if _conn is not None:
        try:
            _conn.close()
        except Exception:
            pass
        _conn = None
        logger.debug("database: shared connection closed")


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

        CREATE TABLE IF NOT EXISTS accounts (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            slug         TEXT UNIQUE NOT NULL,
            name         TEXT NOT NULL,
            niche        TEXT    DEFAULT '',
            language     TEXT    DEFAULT 'tl',
            tts_voice    TEXT    DEFAULT 'fil-PH-BlessicaNeural',
            pillars      TEXT    DEFAULT '["BALITA_NGAYON","JOB_ALERT","OFW_PAMILYA","LUTONG_PALAWAN","HIWAGA_KALIKASAN","KALIKASAN_PALAWAN","GOV_SCHEMES"]',
            persona      TEXT    DEFAULT '',
            interval_min INTEGER DEFAULT 90,
            is_active    INTEGER DEFAULT 1,
            created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        INSERT OR IGNORE INTO accounts (id, slug, name, niche, language, tts_voice)
        VALUES (1, 'default', 'Palawan Creator PH',
                'Palawan community news, OFW families, local food and culture, Philippine government programs',
                'tl', 'fil-PH-BlessicaNeural');

        -- Seed default LLM provider order (gemini first — best free tier / 1M ctx).
        -- INSERT OR IGNORE: won't overwrite a user-customised order.
        INSERT OR IGNORE INTO settings (key, value)
        VALUES ('llm_provider_order', 'gemini,groq,openrouter,pollinations');

        CREATE TABLE IF NOT EXISTS topic_pool (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            account_id      INTEGER DEFAULT 1 REFERENCES accounts(id),
            pillar          TEXT NOT NULL,
            topic           TEXT NOT NULL,
            topic_hash      TEXT NOT NULL UNIQUE,
            source_headline TEXT,
            status          TEXT CHECK(status IN ('queued','used','skipped')) DEFAULT 'queued',
            created_at      TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            used_at         TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS breaking_news_log (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            headline       TEXT NOT NULL,
            headline_hash  TEXT NOT NULL UNIQUE,
            pillar         TEXT,
            detected_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            task_id        INTEGER REFERENCES tasks(id)
        );
    """)
    conn.commit()

    # Indexes on hot query columns (CREATE INDEX IF NOT EXISTS is idempotent)
    for idx_sql in [
        "CREATE INDEX IF NOT EXISTS idx_topic_pool_pillar_acct_status "
        "ON topic_pool (account_id, pillar, status)",
        "CREATE INDEX IF NOT EXISTS idx_post_log_status_posted_at "
        "ON post_log (status, posted_at)",
        "CREATE INDEX IF NOT EXISTS idx_post_log_account_id "
        "ON post_log (account_id)",
        "CREATE INDEX IF NOT EXISTS idx_post_log_pillar_status "
        "ON post_log (pillar, status)",
        "CREATE INDEX IF NOT EXISTS idx_tasks_status "
        "ON tasks (status)",
    ]:
        try:
            conn.execute(idx_sql)
            conn.commit()
        except Exception as _idx_exc:
            logger.debug("index creation no-op: %s", _idx_exc)

    # Migrations — ADD COLUMN is idempotent via try/except
    for migration in [
        "ALTER TABLE tasks      ADD COLUMN account_id INTEGER DEFAULT 1",
        "ALTER TABLE post_log   ADD COLUMN account_id INTEGER DEFAULT 1",
        "ALTER TABLE topic_pool ADD COLUMN account_id INTEGER DEFAULT 1",
        "ALTER TABLE accounts ADD COLUMN custom_prompts    TEXT DEFAULT NULL",
        "ALTER TABLE accounts ADD COLUMN pipeline_settings TEXT DEFAULT NULL",
    ]:
        try:
            conn.execute(migration)
            conn.commit()
        except Exception as _mig_exc:
            logger.debug("migration no-op (column likely exists): %s", _mig_exc)

    # Migration: upgrade stale llm_provider_order if it still matches the OLD
    # default (groq-first).  We only touch it when value is exactly the old
    # default — a customised order is left alone.
    _OLD_ORDER = "groq,openrouter,gemini,pollinations"
    _NEW_ORDER = "gemini,groq,openrouter,pollinations"
    try:
        row = conn.execute(
            "SELECT value FROM settings WHERE key='llm_provider_order'"
        ).fetchone()
        if row and row["value"].strip() == _OLD_ORDER:
            conn.execute(
                "UPDATE settings SET value=? WHERE key='llm_provider_order'",
                (_NEW_ORDER,),
            )
            conn.commit()
    except Exception:
        pass  # non-fatal: router falls back to _DEFAULT_ORDER constant anyway

    conn.close()
