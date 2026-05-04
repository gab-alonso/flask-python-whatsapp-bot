import sqlite3
import time
import os

_db_path: str = os.environ.get("DB_PATH", "threads.db")


def init_db(path: str | None = None) -> None:
    global _db_path
    if path is not None:
        _db_path = path
    with _get_conn() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS user_threads (
                phone TEXT PRIMARY KEY,
                thread_id TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS processed_messages (
                message_id TEXT PRIMARY KEY,
                ts INTEGER NOT NULL
            )
        """)


def _get_conn() -> sqlite3.Connection:
    return sqlite3.connect(_db_path)


def get_thread(phone: str) -> str | None:
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT thread_id FROM user_threads WHERE phone = ?", (phone,)
        ).fetchone()
    return row[0] if row else None


def save_thread(phone: str, thread_id: str) -> None:
    with _get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO user_threads (phone, thread_id) VALUES (?, ?)",
            (phone, thread_id),
        )


def delete_thread(phone: str) -> None:
    with _get_conn() as conn:
        conn.execute("DELETE FROM user_threads WHERE phone = ?", (phone,))


def is_duplicate_message(message_id: str) -> bool:
    """Returns True if message already processed. Purges entries older than 24h."""
    now = int(time.time())
    with _get_conn() as conn:
        conn.execute(
            "DELETE FROM processed_messages WHERE ts < ?", (now - 86400,)
        )
        cursor = conn.execute(
            "INSERT OR IGNORE INTO processed_messages (message_id, ts) VALUES (?, ?)",
            (message_id, now),
        )
        inserted = cursor.rowcount
    return inserted == 0
