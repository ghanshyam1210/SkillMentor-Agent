import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


DEFAULT_DB_PATH = Path(__file__).resolve().parent / "skillmentor.db"
DB_PATH = Path(os.getenv("SKILLMENTOR_DB_PATH", str(DEFAULT_DB_PATH)))


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with connection() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS learning_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                original_goal TEXT NOT NULL,
                adjusted_goal TEXT NOT NULL,
                skill_level TEXT NOT NULL,
                feasibility_status TEXT NOT NULL,
                selected_strategy TEXT NOT NULL,
                learning_plan_json TEXT NOT NULL,
                current_topic TEXT NOT NULL,
                current_lesson TEXT NOT NULL,
                quiz_json TEXT NOT NULL,
                autonomy_trace_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_learning_sessions_user
                ON learning_sessions(user_id, id DESC);

            CREATE TABLE IF NOT EXISTS quiz_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                answers_json TEXT NOT NULL,
                score INTEGER NOT NULL,
                feedback TEXT NOT NULL,
                weakness_type TEXT NOT NULL,
                diagnosis_reason TEXT NOT NULL,
                decision TEXT NOT NULL,
                decision_reason TEXT NOT NULL,
                next_action TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS progress (
                user_id TEXT PRIMARY KEY,
                goal TEXT NOT NULL,
                current_topic TEXT NOT NULL,
                last_score INTEGER,
                weak_areas_json TEXT NOT NULL,
                next_recommended_topic TEXT NOT NULL,
                updated_plan_json TEXT NOT NULL,
                autonomy_trace_json TEXT NOT NULL,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )


def _loads(value: str) -> Any:
    return json.loads(value)


def latest_session(user_id: str) -> dict[str, Any] | None:
    with connection() as conn:
        row = conn.execute(
            "SELECT * FROM learning_sessions WHERE user_id = ? ORDER BY id DESC LIMIT 1",
            (user_id,),
        ).fetchone()
    if row is None:
        return None
    result = dict(row)
    for key in ("learning_plan_json", "quiz_json", "autonomy_trace_json"):
        result[key.removesuffix("_json")] = _loads(result[key])
    return result


def progress_for(user_id: str) -> dict[str, Any] | None:
    with connection() as conn:
        row = conn.execute("SELECT * FROM progress WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        return None
    result = dict(row)
    result["weak_areas"] = _loads(result["weak_areas_json"])
    result["updated_plan"] = _loads(result["updated_plan_json"])
    result["autonomy_trace"] = _loads(result["autonomy_trace_json"])
    return result

