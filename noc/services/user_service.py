import sqlite3
from datetime import UTC, datetime

from core.config import settings


def init_users_table():
    conn = sqlite3.connect(settings.db_path)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            email TEXT NOT NULL UNIQUE,
            name TEXT,
            first_login_at TEXT,
            last_login_at TEXT,
            login_count INTEGER DEFAULT 0
        )
        """
    )
    conn.commit()
    conn.close()


def record_login(email, name):
    now = datetime.now(UTC).isoformat()
    conn = sqlite3.connect(settings.db_path)
    conn.execute(
        """
        INSERT INTO users (email, name, first_login_at, last_login_at, login_count)
        VALUES (?, ?, ?, ?, 1)
        ON CONFLICT(email) DO UPDATE SET
            name = excluded.name,
            last_login_at = excluded.last_login_at,
            login_count = login_count + 1
        """,
        (email, name, now, now),
    )
    conn.commit()
    conn.close()


def get_login_count(email):
    conn = sqlite3.connect(settings.db_path)
    row = conn.execute("SELECT login_count FROM users WHERE email = ?", (email,)).fetchone()
    conn.close()
    if row is None:
        return 0
    return row[0]
