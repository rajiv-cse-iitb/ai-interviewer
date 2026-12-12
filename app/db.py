import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from .config import settings


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(settings.database_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS questions (
          id TEXT PRIMARY KEY, category TEXT NOT NULL, topic TEXT NOT NULL,
          difficulty INTEGER NOT NULL, question_type TEXT NOT NULL, prompt TEXT NOT NULL,
          options_json TEXT, answer_json TEXT, rubric_json TEXT, hints_json TEXT,
          expected_concepts_json TEXT, provider TEXT NOT NULL, model TEXT NOT NULL,
          prompt_version TEXT NOT NULL, created_at TEXT NOT NULL,
          UNIQUE(category, topic, difficulty, question_type, prompt)
        );
        CREATE TABLE IF NOT EXISTS interviews (
          id TEXT PRIMARY KEY, mode TEXT NOT NULL, topics_json TEXT NOT NULL,
          duration_minutes INTEGER NOT NULL, status TEXT NOT NULL,
          current_question_id TEXT, question_index INTEGER NOT NULL DEFAULT 0,
          started_at TEXT NOT NULL, finished_at TEXT,
          llm_provider TEXT, llm_model TEXT
        );
        CREATE TABLE IF NOT EXISTS answers (
          id TEXT PRIMARY KEY, interview_id TEXT NOT NULL, question_id TEXT NOT NULL,
          transcript TEXT, submitted_value TEXT, score REAL, evaluation_json TEXT,
          hints_used INTEGER NOT NULL DEFAULT 0, skipped INTEGER NOT NULL DEFAULT 0,
          created_at TEXT NOT NULL, FOREIGN KEY(interview_id) REFERENCES interviews(id),
          FOREIGN KEY(question_id) REFERENCES questions(id)
        );
        CREATE TABLE IF NOT EXISTS question_usages (
          id TEXT PRIMARY KEY, interview_id TEXT NOT NULL, question_id TEXT NOT NULL,
          created_at TEXT NOT NULL, FOREIGN KEY(interview_id) REFERENCES interviews(id),
          FOREIGN KEY(question_id) REFERENCES questions(id)
        );
        """)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(interviews)").fetchall()}
        if "llm_provider" not in columns:
            conn.execute("ALTER TABLE interviews ADD COLUMN llm_provider TEXT")
        if "llm_model" not in columns:
            conn.execute("ALTER TABLE interviews ADD COLUMN llm_model TEXT")


def row_json(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    result = dict(row)
    for key in ("topics_json", "options_json", "answer_json", "rubric_json", "hints_json", "expected_concepts_json", "evaluation_json"):
        if key in result and result[key] is not None:
            result[key.removesuffix("_json")] = json.loads(result.pop(key))
    return result
