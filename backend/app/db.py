import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "deploysense.db"


def get_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_connection()
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                role TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                linked_associate_id TEXT,
                manager_id TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS skill_verifications (
                verification_id TEXT PRIMARY KEY,
                associate_id TEXT NOT NULL,
                manager_id TEXT NOT NULL,
                manager_name TEXT NOT NULL,
                skill_name TEXT NOT NULL,
                verified_level INTEGER NOT NULL,
                status TEXT NOT NULL,
                notes TEXT DEFAULT '',
                verified_at TEXT NOT NULL,
                UNIQUE(associate_id, skill_name)
            );

            CREATE TABLE IF NOT EXISTS study_schedules (
                associate_id TEXT PRIMARY KEY,
                account_id TEXT NOT NULL,
                target_date TEXT NOT NULL,
                daily_minutes INTEGER NOT NULL,
                plan_json TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS interview_slots (
                slot_id TEXT PRIMARY KEY,
                associate_id TEXT NOT NULL,
                account_id TEXT NOT NULL,
                slot_date TEXT NOT NULL,
                slot_time TEXT NOT NULL,
                panel_type TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notifications (
                notif_id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL,
                category TEXT NOT NULL,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                action_tab TEXT DEFAULT '',
                action_skill TEXT DEFAULT '',
                is_read INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            );
            """
        )
        # Safe migration if existing DB didn't have manager_id column yet
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
        if "manager_id" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN manager_id TEXT")
        conn.execute("UPDATE users SET role = 'manager' WHERE role = 'delivery_manager'")
        conn.commit()
    finally:
        conn.close()


init_db()
