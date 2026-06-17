import json
import sqlite3
from pathlib import Path

from src import config


def get_connection(db_path: str | None = None) -> sqlite3.Connection:
    path = Path(db_path or config.DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str | None = None) -> None:
    with get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS user_preferences (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                departure TEXT,
                budget INTEGER,
                days INTEGER,
                style_tags TEXT,
                companions TEXT,
                pace TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS trip_plans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                title TEXT,
                departure TEXT,
                destination TEXT,
                days INTEGER,
                budget INTEGER,
                plan_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def save_preferences(user_id: str, preferences: dict, db_path: str | None = None) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO user_preferences
            (user_id, departure, budget, days, style_tags, companions, pace)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                preferences.get("departure"),
                preferences.get("budget"),
                preferences.get("days"),
                json.dumps(preferences.get("style_tags", []), ensure_ascii=False),
                preferences.get("companions"),
                preferences.get("pace"),
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def save_plan_record(user_id: str, plan: dict, db_path: str | None = None) -> int:
    init_db(db_path)
    with get_connection(db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO trip_plans
            (user_id, title, departure, destination, days, budget, plan_json)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                plan.get("title", "周末短途旅行方案"),
                plan.get("departure"),
                plan.get("destination"),
                plan.get("days"),
                plan.get("budget"),
                json.dumps(plan, ensure_ascii=False),
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)


def list_plan_records(user_id: str, db_path: str | None = None) -> list[dict]:
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, user_id, title, departure, destination, days, budget, plan_json, created_at
            FROM trip_plans
            WHERE user_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT 20
            """,
            (user_id,),
        ).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        try:
            item["plan"] = json.loads(item.pop("plan_json") or "{}")
        except json.JSONDecodeError:
            item["plan"] = {}
        results.append(item)
    return results

