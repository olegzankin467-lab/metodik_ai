import json
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo


def _default_db_path() -> Path:
    # Explicit override wins (e.g. BOT_DB_PATH=/data/bot.db on Railway Volume).
    override = os.environ.get("BOT_DB_PATH")
    if override:
        return Path(override)
    # Railway injects this automatically when a Volume is attached to the service.
    volume_path = os.environ.get("RAILWAY_VOLUME_MOUNT_PATH")
    if volume_path:
        return Path(volume_path) / "bot.db"
    return Path(__file__).resolve().parent.parent.parent / "data" / "bot.db"


DB_PATH = _default_db_path()
MSK = ZoneInfo("Europe/Moscow")


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    with _connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                reminder_hour INTEGER DEFAULT 18,
                active_crop TEXT DEFAULT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS courses (
                user_id INTEGER NOT NULL,
                crop TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'inactive', -- inactive | active | finished
                reminders_enabled INTEGER NOT NULL DEFAULT 1,
                step_index INTEGER NOT NULL DEFAULT 0,
                started_at TEXT,
                last_action_at TEXT,
                next_reminder_date TEXT, -- YYYY-MM-DD (MSK)
                last_reminded_date TEXT, -- YYYY-MM-DD (MSK)
                PRIMARY KEY (user_id, crop)
            );

            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                crop TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL, -- done | skipped | note
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                note TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS chat_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL, -- user | model
                text TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            -- Full chat mirror for the Mini App: every message, command,
            -- button action, reminder, voice/photo and document, both ways.
            CREATE TABLE IF NOT EXISTS chat_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                direction TEXT NOT NULL, -- user | bot
                kind TEXT NOT NULL,      -- text|voice|photo|document|reminder|action|system
                text TEXT NOT NULL,
                meta TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL
            );
            """
        )
        # Safe migration for existing databases
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()]
        if "city" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN city TEXT DEFAULT NULL")

        # One-time backfill: seed the chat mirror from the existing Gemini
        # chat history so older Q&A shows up in the Mini App immediately.
        events_count = conn.execute("SELECT COUNT(*) AS c FROM chat_events").fetchone()["c"]
        if events_count == 0:
            conn.execute(
                """
                INSERT INTO chat_events (user_id, direction, kind, text, meta, created_at)
                SELECT user_id,
                       CASE WHEN role = 'user' THEN 'user' ELSE 'bot' END,
                       'text', text, '{}', created_at
                FROM chat_history
                ORDER BY id ASC
                """
            )


def ensure_user(user_id: int) -> dict:
    now = datetime.now(MSK).isoformat()
    with _connect() as conn:
        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        if not row:
            conn.execute(
                "INSERT INTO users (user_id, reminder_hour, created_at) VALUES (?, 18, ?)",
                (user_id, now),
            )
            for crop in ("cucumbers", "tomatoes", "peppers"):
                conn.execute(
                    "INSERT OR IGNORE INTO courses (user_id, crop) VALUES (?, ?)",
                    (user_id, crop),
                )
            row = conn.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row)


def set_reminder_hour(user_id: int, hour: int) -> None:
    ensure_user(user_id)
    with _connect() as conn:
        conn.execute("UPDATE users SET reminder_hour = ? WHERE user_id = ?", (hour, user_id))


def set_active_crop(user_id: int, crop: str | None) -> None:
    ensure_user(user_id)
    with _connect() as conn:
        conn.execute("UPDATE users SET active_crop = ? WHERE user_id = ?", (crop, user_id))


def get_course(user_id: int, crop: str) -> dict:
    ensure_user(user_id)
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM courses WHERE user_id = ? AND crop = ?",
            (user_id, crop),
        ).fetchone()
        if not row:
            conn.execute(
                "INSERT INTO courses (user_id, crop) VALUES (?, ?)",
                (user_id, crop),
            )
            row = conn.execute(
                "SELECT * FROM courses WHERE user_id = ? AND crop = ?",
                (user_id, crop),
            ).fetchone()
        return dict(row)


def get_all_courses(user_id: int) -> list[dict]:
    ensure_user(user_id)
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM courses WHERE user_id = ?", (user_id,)).fetchall()
        return [dict(r) for r in rows]


def start_course(user_id: int, crop: str, reset: bool = False) -> dict:
    ensure_user(user_id)
    now = datetime.now(MSK)
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    course = get_course(user_id, crop)
    new_step = 0 if reset or course["status"] == "finished" else course["step_index"]
    with _connect() as conn:
        conn.execute(
            """
            UPDATE courses
            SET status = 'active',
                reminders_enabled = 1,
                step_index = ?,
                started_at = ?,
                last_action_at = ?,
                next_reminder_date = ?
            WHERE user_id = ? AND crop = ?
            """,
            (new_step, now.isoformat(), now.isoformat(), tomorrow, user_id, crop),
        )
    return get_course(user_id, crop)


def finish_course(user_id: int, crop: str) -> None:
    ensure_user(user_id)
    with _connect() as conn:
        conn.execute(
            """
            UPDATE courses
            SET status = 'finished',
                reminders_enabled = 0,
                next_reminder_date = NULL
            WHERE user_id = ? AND crop = ?
            """,
            (user_id, crop),
        )


def toggle_reminders(user_id: int, crop: str, enabled: bool | None = None) -> bool:
    course = get_course(user_id, crop)
    new_val = (not bool(course["reminders_enabled"])) if enabled is None else enabled
    with _connect() as conn:
        conn.execute(
            "UPDATE courses SET reminders_enabled = ? WHERE user_id = ? AND crop = ?",
            (1 if new_val else 0, user_id, crop),
        )
    return new_val


def advance_step(user_id: int, crop: str, next_interval_days: int, action_title: str, status: str) -> None:
    now = datetime.now(MSK)
    # Напоминание приходит за день до следующего шага (минимум завтра)
    remind_in = max(1, next_interval_days - 1) if next_interval_days > 1 else 1
    next_date = (now + timedelta(days=remind_in)).strftime("%Y-%m-%d")
    course = get_course(user_id, crop)
    with _connect() as conn:
        conn.execute(
            """
            UPDATE courses
            SET step_index = ?,
                last_action_at = ?,
                next_reminder_date = ?,
                last_reminded_date = NULL
            WHERE user_id = ? AND crop = ?
            """,
            (course["step_index"] + 1, now.isoformat(), next_date, user_id, crop),
        )
        conn.execute(
            "INSERT INTO logs (user_id, crop, action, status, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, crop, action_title, status, now.isoformat()),
        )


def go_back_step(user_id: int, crop: str) -> None:
    ensure_user(user_id)
    course = get_course(user_id, crop)
    if course["step_index"] <= 0:
        return
    now = datetime.now(MSK)
    tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%d")
    with _connect() as conn:
        conn.execute(
            """
            UPDATE courses
            SET step_index = ?,
                last_action_at = ?,
                next_reminder_date = ?,
                last_reminded_date = NULL
            WHERE user_id = ? AND crop = ?
            """,
            (course["step_index"] - 1, now.isoformat(), tomorrow, user_id, crop),
        )


def add_log(user_id: int, crop: str, action: str, status: str = "note") -> None:
    now = datetime.now(MSK).isoformat()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO logs (user_id, crop, action, status, created_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, crop, action, status, now),
        )


def get_logs(user_id: int, crop: str, limit: int = 10) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT * FROM logs
            WHERE user_id = ? AND crop = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, crop, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def add_memory(user_id: int, note: str) -> None:
    now = datetime.now(MSK).isoformat()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO memories (user_id, note, created_at) VALUES (?, ?, ?)",
            (user_id, note.strip(), now),
        )


def get_memories(user_id: int, limit: int = 30) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT * FROM memories WHERE user_id = ? ORDER BY id DESC LIMIT ?",
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in rows]


def clear_memories(user_id: int) -> None:
    with _connect() as conn:
        conn.execute("DELETE FROM memories WHERE user_id = ?", (user_id,))


def add_chat_message(user_id: int, role: str, text: str) -> None:
    now = datetime.now(MSK).isoformat()
    with _connect() as conn:
        conn.execute(
            "INSERT INTO chat_history (user_id, role, text, created_at) VALUES (?, ?, ?, ?)",
            (user_id, role, text, now),
        )
        # Keep last 200 messages per user (enough for the Mini App request log;
        # Gemini context still uses only the most recent 12 via get_chat_history)
        conn.execute(
            """
            DELETE FROM chat_history
            WHERE user_id = ? AND id NOT IN (
                SELECT id FROM chat_history WHERE user_id = ? ORDER BY id DESC LIMIT 200
            )
            """,
            (user_id, user_id),
        )


def get_chat_history(user_id: int, limit: int = 12) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT role, text FROM chat_history
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]


def get_full_history(user_id: int, limit: int = 200) -> list[dict]:
    # Latest N messages (DESC), then flip back to chronological order so the
    # Mini App always shows the most recent questions, never the oldest chunk.
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT role, text, created_at FROM chat_history
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]


def add_chat_event(
    user_id: int,
    direction: str,
    kind: str,
    text: str,
    meta: dict | None = None,
) -> int | None:
    """Append one entry to the full chat mirror used by the Mini App."""
    try:
        now = datetime.now(MSK).isoformat()
        with _connect() as conn:
            cur = conn.execute(
                "INSERT INTO chat_events (user_id, direction, kind, text, meta, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, direction, kind, text, json.dumps(meta or {}, ensure_ascii=False), now),
            )
            # Keep the mirror bounded (latest 500 events per user).
            conn.execute(
                """
                DELETE FROM chat_events
                WHERE user_id = ? AND id NOT IN (
                    SELECT id FROM chat_events WHERE user_id = ? ORDER BY id DESC LIMIT 500
                )
                """,
                (user_id, user_id),
            )
            return cur.lastrowid
    except Exception:
        return None


def _event_rows(user_id: int, since_id: int, limit: int) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, direction, kind, text, meta, created_at FROM chat_events
            WHERE user_id = ? AND id > ?
            ORDER BY id ASC
            LIMIT ?
            """,
            (user_id, since_id, limit),
        ).fetchall()
    events = []
    for r in rows:
        ev = dict(r)
        try:
            ev["meta"] = json.loads(ev["meta"] or "{}")
        except Exception:
            ev["meta"] = {}
        events.append(ev)
    return events


def get_chat_events(user_id: int, since_id: int = 0, limit: int = 200) -> list[dict]:
    return _event_rows(user_id, since_id, limit)


def get_latest_chat_events(user_id: int, limit: int = 200) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, direction, kind, text, meta, created_at FROM chat_events
            WHERE user_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (user_id, limit),
        ).fetchall()
    events = []
    for r in reversed(rows):
        ev = dict(r)
        try:
            ev["meta"] = json.loads(ev["meta"] or "{}")
        except Exception:
            ev["meta"] = {}
        events.append(ev)
    return events


def get_due_reminders(current_hour: int, today_str: str) -> list[dict]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT c.*, u.reminder_hour
            FROM courses c
            JOIN users u ON u.user_id = c.user_id
            WHERE c.status = 'active'
              AND c.reminders_enabled = 1
              AND u.reminder_hour = ?
              AND c.next_reminder_date IS NOT NULL
              AND c.next_reminder_date <= ?
              AND (c.last_reminded_date IS NULL OR c.last_reminded_date < ?)
            """,
            (current_hour, today_str, today_str),
        ).fetchall()
        return [dict(r) for r in rows]


def mark_reminded(user_id: int, crop: str, today_str: str) -> None:
    with _connect() as conn:
        conn.execute(
            "UPDATE courses SET last_reminded_date = ? WHERE user_id = ? AND crop = ?",
            (today_str, user_id, crop),
        )
