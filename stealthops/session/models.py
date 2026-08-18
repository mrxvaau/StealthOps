from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional


@dataclass
class SessionRecord:
    session_id: str
    objective: str
    mode: str
    status: str
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: Optional[str] = None
    command_count: int = 0
    llm_call_count: int = 0


@dataclass
class CommandLogRecord:
    command_id: str
    session_id: str
    command: str
    shell: str
    risk: str
    status: str
    stdout: str
    stderr: str
    exit_code: int
    duration_ms: int
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
