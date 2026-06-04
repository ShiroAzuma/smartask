"""
database.py — SQLite schema, initialization, and CRUD operations.
"""

import sqlite3
import logging
from datetime import datetime
from typing import Optional

from config import DB_PATH

logger = logging.getLogger(__name__)


def get_connection() -> sqlite3.Connection:
    """Return a thread-safe SQLite connection with row_factory enabled."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    """Create tables if they don't exist yet."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                text        TEXT    NOT NULL,
                deadline    TEXT,           -- ISO-8601 datetime string or NULL
                status      TEXT    NOT NULL DEFAULT 'pending',  -- pending | done | deleted
                priority    INTEGER NOT NULL DEFAULT 2,          -- 1=high 2=normal 3=low
                recurrence  TEXT,           -- cron-like string, e.g. "0 9 * * 1" or NULL
                created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS reminders (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id     INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
                send_at     TEXT    NOT NULL,  -- ISO-8601
                sent        INTEGER NOT NULL DEFAULT 0,  -- 0 = pending, 1 = sent
                created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
            );
        """)
    logger.info("Database initialised at %s", DB_PATH)


# ──────────────────────────── Tasks ────────────────────────────

def create_task(
    text: str,
    deadline: Optional[datetime] = None,
    priority: int = 2,
    recurrence: Optional[str] = None,
) -> int:
    """Insert a task and return its new id."""
    dl_str = deadline.isoformat() if deadline else None
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO tasks (text, deadline, priority, recurrence) VALUES (?,?,?,?)",
            (text, dl_str, priority, recurrence),
        )
        return cur.lastrowid


def list_pending_tasks() -> list[sqlite3.Row]:
    """Return all non-done, non-deleted tasks ordered by deadline."""
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT * FROM tasks
            WHERE status = 'pending'
            ORDER BY
                CASE WHEN deadline IS NULL THEN 1 ELSE 0 END,
                deadline ASC,
                priority ASC
            """
        ).fetchall()


def get_task(task_id: int) -> Optional[sqlite3.Row]:
    with get_connection() as conn:
        return conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()


def mark_task_done(task_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE tasks SET status='done' WHERE id=? AND status='pending'", (task_id,)
        )
        return cur.rowcount > 0


def delete_task(task_id: int) -> bool:
    with get_connection() as conn:
        cur = conn.execute(
            "UPDATE tasks SET status='deleted' WHERE id=? AND status='pending'", (task_id,)
        )
        return cur.rowcount > 0


# ──────────────────────────── Reminders ────────────────────────────

def create_reminder(task_id: int, send_at: datetime) -> int:
    with get_connection() as conn:
        cur = conn.execute(
            "INSERT INTO reminders (task_id, send_at) VALUES (?,?)",
            (task_id, send_at.isoformat()),
        )
        return cur.lastrowid


def get_due_reminders() -> list[sqlite3.Row]:
    """Reminders whose send_at <= now and have not been sent yet."""
    now = datetime.now().isoformat()
    with get_connection() as conn:
        return conn.execute(
            """
            SELECT r.*, t.text AS task_text, t.recurrence
            FROM reminders r
            JOIN tasks t ON r.task_id = t.id
            WHERE r.sent = 0
              AND r.send_at <= ?
              AND t.status = 'pending'
            """,
            (now,),
        ).fetchall()


def mark_reminder_sent(reminder_id: int) -> None:
    with get_connection() as conn:
        conn.execute("UPDATE reminders SET sent=1 WHERE id=?", (reminder_id,))
