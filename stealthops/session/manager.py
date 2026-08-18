import sqlite3
import uuid
import logging
from pathlib import Path
from datetime import datetime, timezone
from typing import Optional, List
from stealthops.config import Settings, get_settings
from stealthops.session.models import SessionRecord, CommandLogRecord

logger = logging.getLogger("stealthops.session")


class SessionManager:
    """Manages agent session metadata and SQLite persistence."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.db_path = self.settings.ensure_data_dir() / "sessions.db"
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    objective TEXT,
                    mode TEXT,
                    status TEXT,
                    created_at TEXT,
                    completed_at TEXT,
                    command_count INTEGER DEFAULT 0,
                    llm_call_count INTEGER DEFAULT 0
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS command_logs (
                    command_id TEXT PRIMARY KEY,
                    session_id TEXT,
                    command TEXT,
                    shell TEXT,
                    risk TEXT,
                    status TEXT,
                    stdout TEXT,
                    stderr TEXT,
                    exit_code INTEGER,
                    duration_ms INTEGER,
                    created_at TEXT,
                    FOREIGN KEY(session_id) REFERENCES sessions(session_id)
                )
                """
            )
            conn.commit()

    def create_session(self, objective: str, mode: str) -> SessionRecord:
        session_id = f"sess-{uuid.uuid4().hex[:8]}"
        record = SessionRecord(
            session_id=session_id,
            objective=objective,
            mode=mode,
            status="ACTIVE",
        )
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO sessions (session_id, objective, mode, status, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    record.session_id,
                    record.objective,
                    record.mode,
                    record.status,
                    record.created_at,
                ),
            )
            conn.commit()
        return record

    def update_session_status(
        self, session_id: str, status: str, command_count: int, llm_call_count: int
    ):
        completed_at = datetime.now(timezone.utc).isoformat() if status in ("COMPLETED", "STOPPED", "FAILED", "BLOCKED") else None
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                UPDATE sessions
                SET status = ?, completed_at = ?, command_count = ?, llm_call_count = ?
                WHERE session_id = ?
                """,
                (status, completed_at, command_count, llm_call_count, session_id),
            )
            conn.commit()

    def log_command(self, record: CommandLogRecord):
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                INSERT INTO command_logs (command_id, session_id, command, shell, risk, status, stdout, stderr, exit_code, duration_ms, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    record.command_id,
                    record.session_id,
                    record.command,
                    record.shell,
                    record.risk,
                    record.status,
                    record.stdout,
                    record.stderr,
                    record.exit_code,
                    record.duration_ms,
                    record.created_at,
                ),
            )
            conn.commit()

    def get_recent_sessions(self, limit: int = 5) -> List[SessionRecord]:
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute(
                """
                SELECT session_id, objective, mode, status, created_at, completed_at, command_count, llm_call_count
                FROM sessions ORDER BY created_at DESC LIMIT ?
                """,
                (limit,),
            )
            rows = cursor.fetchall()
            return [
                SessionRecord(
                    session_id=r[0],
                    objective=r[1],
                    mode=r[2],
                    status=r[3],
                    created_at=r[4],
                    completed_at=r[5],
                    command_count=r[6],
                    llm_call_count=r[7],
                )
                for r in rows
            ]
