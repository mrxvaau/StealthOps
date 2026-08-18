import time
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field
from stealthops.events import AgentEvent, EventType
from stealthops.policy.approval import ApprovalRequest


@dataclass
class UIState:
    """Reactive state store for StealthOps Textual TUI."""
    session_id: str = "STANDBY"
    objective: str = "No objective active"
    status: str = "ONLINE"
    mode: str = "approval"
    approval_mode: str = "always"
    provider: str = "Unknown"
    model: str = "Unknown"
    target_os: str = "Linux (Target PC)"

    command_count: int = 0
    llm_call_count: int = 0
    start_time: Optional[float] = None

    llm_status: str = "CONFIGURED"
    usb_hid_status: str = "READY"
    usb_acm_status: str = "READY"
    target_status: str = "CONNECTED"

    active_approval: Optional[ApprovalRequest] = None
    last_output: str = ""
    events: List[AgentEvent] = field(default_factory=list)

    @property
    def elapsed_seconds(self) -> int:
        if not self.start_time:
            return 0
        return int(time.time() - self.start_time)

    def format_elapsed(self) -> str:
        s = self.elapsed_seconds
        mins, secs = divmod(s, 60)
        hrs, mins = divmod(mins, 60)
        if hrs > 0:
            return f"{hrs:02d}:{mins:02d}:{secs:02d}"
        return f"{mins:02d}:{secs:02d}"
