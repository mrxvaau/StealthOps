from abc import ABC, abstractmethod
from typing import Dict, Any, Tuple
from stealthops.llm.schemas import CommandResult


class InputAdapter(ABC):
    """Abstract interface for target input channel (e.g. USB HID)."""

    @abstractmethod
    async def connect(self) -> bool: ...

    @abstractmethod
    async def send_text(self, text: str) -> bool: ...

    @abstractmethod
    async def press_enter(self) -> bool: ...

    @abstractmethod
    async def disconnect(self) -> bool: ...


class OutputAdapter(ABC):
    """Abstract interface for target output channel (e.g. USB Serial)."""

    @abstractmethod
    async def connect(self) -> bool: ...

    @abstractmethod
    async def capture(self, command_id: str, timeout_s: float) -> Tuple[str, str, int, bool]:
        """Returns (stdout, stderr, exit_code, output_truncated)."""
        ...

    @abstractmethod
    async def disconnect(self) -> bool: ...


class TargetAdapter(ABC):
    """Abstract interface representing the external target environment."""

    @abstractmethod
    async def connect(self) -> bool: ...

    @abstractmethod
    async def execute_command(
        self, command_id: str, command: str, shell: str = "bash", timeout_s: float = 30.0
    ) -> CommandResult: ...

    @abstractmethod
    async def disconnect(self) -> bool: ...
