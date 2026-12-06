"""Lightweight SQLite persistence for chat interaction logs and allergen constraints."""

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from typing import Any, Optional, Sequence

from src.backend.config import settings


def _resolve_db_path(db_path: Optional[Path | str] = None) -> Path:
    """Resolve a filesystem path from an explicit path or settings.database_url."""
    if db_path is not None:
        return Path(db_path)

    raw_url = settings.database_url.strip()
    if raw_url.startswith("sqlite:///"):
        raw_url = raw_url.removeprefix("sqlite:///")
    return Path(raw_url or "smart_menu.db")


def _connect(db_path: Optional[Path | str] = None) -> sqlite3.Connection:
    """Open a SQLite connection with row dictionary access enabled."""
    target = _resolve_db_path(db_path)
    if str(target) != ":memory:":
        target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target))
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: Optional[Path | str] = None) -> None:
    """Create the chat_logs table if it does not already exist."""
    with closing(_connect(db_path)) as conn:
        with conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    user_message TEXT NOT NULL,
                    assistant_reply TEXT NOT NULL,
                    excluded_allergens TEXT NOT NULL,
                    exclude_traces INTEGER NOT NULL DEFAULT 1,
                    recommended_dish_ids TEXT NOT NULL,
                    safe_dish_count INTEGER NOT NULL DEFAULT 0
                )
                """
            )


def log_chat_turn(
    user_message: str,
    assistant_reply: str,
    excluded_allergens: Optional[Sequence[str]] = None,
    exclude_traces: bool = True,
    recommended_dish_ids: Optional[Sequence[int]] = None,
    safe_dish_count: int = 0,
    db_path: Optional[Path | str] = None,
) -> int:
    """Save a single chat turn and its active allergen constraints, returning row ID."""
    init_db(db_path)
    timestamp = datetime.now(timezone.utc).isoformat()
    allergens_json = json.dumps(list(excluded_allergens or []))
    dish_ids_json = json.dumps(list(recommended_dish_ids or []))

    with closing(_connect(db_path)) as conn:
        with conn:
            cursor = conn.execute(
                """
                INSERT INTO chat_logs (
                    created_at,
                    user_message,
                    assistant_reply,
                    excluded_allergens,
                    exclude_traces,
                    recommended_dish_ids,
                    safe_dish_count
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    timestamp,
                    user_message,
                    assistant_reply,
                    allergens_json,
                    int(bool(exclude_traces)),
                    dish_ids_json,
                    safe_dish_count,
                ),
            )
            return int(cursor.lastrowid)


def get_recent_logs(
    limit: int = 20,
    db_path: Optional[Path | str] = None,
) -> list[dict[str, Any]]:
    """Return the most recent chat interaction logs ordered newest first."""
    if limit <= 0:
        return []

    init_db(db_path)
    with closing(_connect(db_path)) as conn:
        rows = conn.execute(
            """
            SELECT
                id,
                created_at,
                user_message,
                assistant_reply,
                excluded_allergens,
                exclude_traces,
                recommended_dish_ids,
                safe_dish_count
            FROM chat_logs
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        {
            "id": row["id"],
            "created_at": row["created_at"],
            "user_message": row["user_message"],
            "assistant_reply": row["assistant_reply"],
            "excluded_allergens": json.loads(row["excluded_allergens"]),
            "exclude_traces": bool(row["exclude_traces"]),
            "recommended_dish_ids": json.loads(row["recommended_dish_ids"]),
            "safe_dish_count": row["safe_dish_count"],
        }
        for row in rows
    ]
