import time
from dataclasses import dataclass
from stealthops.config import Settings, get_settings


@dataclass
class LimitCheckResult:
    exceeded: bool
    reason: str = ""


class SafetyLimits:
    """Enforces execution runtime, command count, LLM call, and error limits."""

    def __init__(self, settings: Settings = None):
        self.settings = settings or get_settings()
        self.start_time: float = time.time()
        self.command_count: int = 0
        self.llm_call_count: int = 0
        self.consecutive_failures: int = 0

    def reset(self):
        self.start_time = time.time()
        self.command_count = 0
        self.llm_call_count = 0
        self.consecutive_failures = 0

    def record_command(self, success: bool):
        self.command_count += 1
        if success:
            self.consecutive_failures = 0
        else:
            self.consecutive_failures += 1

    def record_llm_call(self):
        self.llm_call_count += 1

    def check(self) -> LimitCheckResult:
        elapsed = time.time() - self.start_time
        if elapsed > self.settings.max_runtime_seconds:
            return LimitCheckResult(
                exceeded=True,
                reason=f"Max runtime limit ({self.settings.max_runtime_seconds}s) exceeded.",
            )

        if self.command_count >= self.settings.max_commands:
            return LimitCheckResult(
                exceeded=True,
                reason=f"Max command count ({self.settings.max_commands}) reached.",
            )

        if self.llm_call_count >= self.settings.max_llm_calls:
            return LimitCheckResult(
                exceeded=True,
                reason=f"Max LLM call limit ({self.settings.max_llm_calls}) reached.",
            )

        if self.consecutive_failures >= self.settings.max_consecutive_failures:
            return LimitCheckResult(
                exceeded=True,
                reason=f"Max consecutive failures ({self.settings.max_consecutive_failures}) reached.",
            )

        return LimitCheckResult(exceeded=False)
