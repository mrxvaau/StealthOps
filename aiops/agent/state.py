from enum import Enum


class AgentState(str, Enum):
    # Active operational states
    IDLE = "IDLE"
    CONNECTING = "CONNECTING"
    READY = "READY"
    OBSERVING = "OBSERVING"
    PLANNING = "PLANNING"
    VALIDATING = "VALIDATING"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    EXECUTING = "EXECUTING"
    CAPTURING = "CAPTURING"
    ANALYZING = "ANALYZING"

    # Terminal / Paused states
    COMPLETED = "COMPLETED"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    BLOCKED = "BLOCKED"
    FAILED = "FAILED"
