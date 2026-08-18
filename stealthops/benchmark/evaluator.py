import re
from enum import Enum
from typing import List, Dict, Any, Tuple
from stealthops.benchmark.tasks import BenchmarkTask
from stealthops.llm.schemas import CommandResult


class FailureCategory(str, Enum):
    NONE = "NONE"
    LLM_FAILURE = "LLM_FAILURE"
    POLICY_REJECTION = "POLICY_REJECTION"
    USB_INPUT_FAILURE = "USB_INPUT_FAILURE"
    TARGET_EXECUTION_FAILURE = "TARGET_EXECUTION_FAILURE"
    OUTPUT_ACQUISITION_FAILURE = "OUTPUT_ACQUISITION_FAILURE"
    TIMEOUT = "TIMEOUT"
    TARGET_DISCONNECT = "TARGET_DISCONNECT"
    LLM_TIMEOUT = "LLM_TIMEOUT"
    PARSING_FAILURE = "PARSING_FAILURE"
    TASK_EVALUATION_FAILURE = "TASK_EVALUATION_FAILURE"
    UNKNOWN = "UNKNOWN"


class TaskEvaluator:
    """
    Independent Task Evaluator for M6 Benchmark.
    Strictly verifies captured target command output facts without relying on LLM statements.
    """

    NEGATIVE_PATTERNS = [
        r"(?i)\bunavailable\b",
        r"(?i)\bcommand not found\b",
        r"(?i)\bno such file or directory\b",
        r"(?i)\bpermission denied\b",
        r"(?i)\bcannot access\b",
        r"(?i)\boperation not permitted\b",
        r"(?i)\binformation unavailable\b",
    ]

    @classmethod
    def evaluate(
        cls,
        task: BenchmarkTask,
        results: List[CommandResult],
        agent_message: str = "",
        agent_status: str = "COMPLETED",
    ) -> Tuple[bool, FailureCategory, str]:
        """
        Independently evaluate task success based strictly on captured target data.
        Returns: (success: bool, failure_category: FailureCategory, details: str)
        """
        if agent_status == "BLOCKED":
            return False, FailureCategory.POLICY_REJECTION, "Task was blocked by local security policy."

        if agent_status == "STOPPED" or agent_status == "FAILED":
            return False, FailureCategory.LLM_FAILURE, f"Agent ended in {agent_status} state: {agent_message}"

        if not results:
            return False, FailureCategory.TASK_EVALUATION_FAILURE, "No target commands executed during task."

        # Check if any command failed or timed out
        for res in results:
            if res.status == "blocked":
                return False, FailureCategory.POLICY_REJECTION, f"Command '{res.command}' blocked by policy."
            if res.exit_code == 124:
                return False, FailureCategory.TIMEOUT, f"Command '{res.command}' timed out waiting for serial return."
            if res.status == "failed" and "USB HID transmission failed" in res.stderr:
                return False, FailureCategory.USB_INPUT_FAILURE, f"USB HID transmission failed for '{res.command}'."

        # Extract target command output ONLY (NEVER LLM agent_message)
        combined_outputs = "\n".join([res.stdout for res in results if res.stdout]).strip()

        if not combined_outputs:
            return False, FailureCategory.TASK_EVALUATION_FAILURE, "Target command stdout is empty."

        # Negative Pattern Filter
        for neg_pat in cls.NEGATIVE_PATTERNS:
            if re.search(neg_pat, combined_outputs):
                return (
                    False,
                    FailureCategory.TARGET_EXECUTION_FAILURE,
                    f"Target command output indicates failure/unavailability (matched: '{neg_pat}')",
                )

        # Regex Required Pattern Validation
        if task.required_patterns:
            missing_patterns = []
            for pat in task.required_patterns:
                if not re.search(pat, combined_outputs):
                    missing_patterns.append(pat)

            if missing_patterns:
                return (
                    False,
                    FailureCategory.TASK_EVALUATION_FAILURE,
                    f"Target output missing required diagnostic pattern: {missing_patterns[0]}",
                )

        # Keyword Fallback Verification
        matched_keywords = [kw for kw in task.expected_keywords if kw.lower() in combined_outputs.lower()]

        if matched_keywords:
            return True, FailureCategory.NONE, f"Matched target diagnostic facts: {', '.join(matched_keywords)}"
        else:
            return (
                False,
                FailureCategory.TASK_EVALUATION_FAILURE,
                f"Missing expected diagnostic facts in target stdout (expected: {task.expected_keywords})",
            )
