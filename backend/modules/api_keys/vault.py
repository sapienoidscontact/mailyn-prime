import os
from cryptography.fernet import Fernet
from backend.database import get_connection

_fernet_instance: Fernet | None = None


def _fernet() -> Fernet:
    global _fernet_instance
    if _fernet_instance is None:
        key = os.environ.get("FERNET_KEY")
        if not key:
            raise RuntimeError("FERNET_KEY environment variable is not set")
        _fernet_instance = Fernet(key.encode())
    return _fernet_instance


async def get_key(provider: str) -> str | None:
    conn = get_connection()
    row = conn.execute(
        "SELECT encrypted_key FROM api_keys WHERE provider = ?", (provider,)
    ).fetchone()
    conn.close()
    if not row:
        return None
    return _fernet().decrypt(row["encrypted_key"].encode()).decode()


async def set_key(provider: str, plaintext: str) -> None:
    encrypted = _fernet().encrypt(plaintext.encode()).decode()
    conn = get_connection()
    conn.execute(
        "INSERT INTO api_keys (provider, encrypted_key) VALUES (?, ?)"
        " ON CONFLICT(provider) DO UPDATE SET encrypted_key = excluded.encrypted_key",
        (provider, encrypted),
    )
    conn.commit()
    conn.close()


async def delete_key(provider: str) -> None:
    conn = get_connection()
    conn.execute("DELETE FROM api_keys WHERE provider = ?", (provider,))
    conn.commit()
    conn.close()


async def get_setting(key: str) -> str | None:
    conn = get_connection()
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    conn.close()
    return row["value"] if row else None


async def set_setting(key: str, value: str) -> None:
    conn = get_connection()
    conn.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?)"
        " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, value),
    )
    conn.commit()
    conn.close()
