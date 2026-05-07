from backend.database import get_connection
from backend.config import DEFAULT_NICHE


def get_active_niche() -> str:
    conn = get_connection()
    row = conn.execute(
        "SELECT name FROM niches WHERE is_active = 1 ORDER BY id DESC LIMIT 1"
    ).fetchone()
    conn.close()
    return row["name"] if row else DEFAULT_NICHE


def set_niche(name: str, description: str = "") -> None:
    conn = get_connection()
    conn.execute("UPDATE niches SET is_active = 0")
    conn.execute(
        "INSERT INTO niches (name, description, is_active) VALUES (?, ?, 1)",
        (name, description),
    )
    conn.commit()
    conn.close()


def list_niches() -> list[dict]:
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, name, description, is_active, created_at FROM niches ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]
