from enum import Enum
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field


class ActionType(str, Enum):
    EXECUTE_COMMAND = "execute_command"
    REQUEST_USER = "request_user"
    COMPLETE = "complete"
    STOP = "stop"


class StructuredAction(BaseModel):
    """Pydantic model enforcing structured action format returned by LLM."""

    action: ActionType = Field(
        ..., description="Action type: execute_command, request_user, complete, stop"
    )
    shell: Optional[str] = Field(
        default="bash", description="Target shell: bash, cmd, powershell"
    )
    command: Optional[str] = Field(
        default=None, description="Exact target shell command string"
    )
    reason: str = Field(
        ..., description="Rationale for why this action is being taken"
    )
    risk: Optional[str] = Field(
        default="low", description="Self-assessed risk level: low, medium, high"
    )
    expected_observation: Optional[str] = Field(
        default=None, description="What the command output is expected to show"
    )
    completion_condition: Optional[str] = Field(
        default=None, description="Condition that will satisfy the task objective"
    )
    user_message: Optional[str] = Field(
        default=None, description="Message to present to user if request_user or complete"
    )


class CommandResult(BaseModel):
    """Command execution result from target environment."""

    command_id: str
    status: str  # success, failed, timeout, cancelled, blocked
    shell: str
    command: str
    stdout: str
    stderr: str
    exit_code: int
    duration_ms: int
    output_truncated: bool = False


class HistoryItem(BaseModel):
    command_id: str
    command: str
    stdout: str
    stderr: str
    exit_code: int
    duration_ms: int
    output_truncated: bool = False


class LLMContext(BaseModel):
    """Context sent to LLM provider for decision making."""

    system_prompt: str
    user_objective: str
    target_environment: str = "linux"
    current_shell: str = "bash"
    privilege_level: str = "unknown"
    agent_mode: str = "read_only"
    current_state: str = "PLANNING"
    recent_history: List[HistoryItem] = Field(default_factory=list)
    available_actions: List[str] = Field(
        default_factory=lambda: [
            "execute_command",
            "request_user",
            "complete",
            "stop",
        ]
    )
