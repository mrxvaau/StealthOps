import time
from enum import Enum
from dataclasses import dataclass, field
from typing import Any, Dict, List, Callable, Optional


class EventType(str, Enum):
    """Core event types emitted by StealthOps agent loop and subsystems."""
    SESSION_STARTED = "SESSION_STARTED"
    USER_MESSAGE = "USER_MESSAGE"
    LLM_THINKING = "LLM_THINKING"
    ACTION_PROPOSED = "ACTION_PROPOSED"
    POLICY_EVALUATED = "POLICY_EVALUATED"
    APPROVAL_REQUIRED = "APPROVAL_REQUIRED"
    APPROVAL_GRANTED = "APPROVAL_GRANTED"
    APPROVAL_DENIED = "APPROVAL_DENIED"
    COMMAND_TRANSMITTING = "COMMAND_TRANSMITTING"
    COMMAND_SENT = "COMMAND_SENT"
    TARGET_OUTPUT = "TARGET_OUTPUT"
    COMMAND_COMPLETED = "COMMAND_COMPLETED"
    COMMAND_FAILED = "COMMAND_FAILED"
    LLM_ERROR = "LLM_ERROR"
    USB_CONNECTED = "USB_CONNECTED"
    USB_DISCONNECTED = "USB_DISCONNECTED"
    SESSION_PAUSED = "SESSION_PAUSED"
    SESSION_STOPPED = "SESSION_STOPPED"
    SESSION_COMPLETED = "SESSION_COMPLETED"


@dataclass
class AgentEvent:
    """Structured event representation for UI/external consumers."""
    event_type: EventType
    timestamp: float = field(default_factory=time.time)
    data: Dict[str, Any] = field(default_factory=dict)
    message: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type.value,
            "timestamp": self.timestamp,
            "data": self.data,
            "message": self.message,
        }


EventCallback = Callable[[AgentEvent], None]


class EventDispatcher:
    """Lightweight event dispatcher allowing subscribers to receive agent events."""

    def __init__(self):
        self._listeners: List[EventCallback] = []

    def subscribe(self, callback: EventCallback) -> None:
        """Register a callback listener for events."""
        if callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback: EventCallback) -> None:
        """Remove a registered callback listener."""
        if callback in self._listeners:
            self._listeners.remove(callback)

    def dispatch(self, event: AgentEvent) -> None:
        """Broadcast an event to all registered listeners."""
        for listener in self._listeners:
            try:
                listener(event)
            except Exception:
                # Event listeners must not break core loop execution
                pass
