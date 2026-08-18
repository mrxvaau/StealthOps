import sys
import time
import asyncio
import logging
from abc import ABC, abstractmethod
from enum import Enum
from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from stealthops.policy.risk import RiskLevel
from stealthops.policy.validator import PolicyValidator
from stealthops.llm.schemas import StructuredAction

logger = logging.getLogger("stealthops.policy.approval")


class ApprovalMode(str, Enum):
    ALWAYS = "always"
    RISKY = "risky"
    AUTO = "auto"


class ApprovalDecision(str, Enum):
    APPROVE = "approve"
    DENY = "deny"
    TIMEOUT = "timeout"
    CANCEL = "cancel"


@dataclass
class ApprovalRequest:
    command_id: str
    command: str
    risk: str
    reason: str
    target: str = "Remote Target PC"
    policy_decision: str = "ALLOW"


class ApprovalProvider(ABC):
    """Abstract interface for human-in-the-loop approval providers."""

    @abstractmethod
    async def request_approval(
        self, request: ApprovalRequest, timeout_s: float = 60.0
    ) -> ApprovalDecision: ...


class InteractiveApprovalProvider(ApprovalProvider):
    """CLI-based interactive human approval gate with rich display, secret redaction, and timeout."""

    async def request_approval(
        self, request: ApprovalRequest, timeout_s: float = 60.0
    ) -> ApprovalDecision:
        # Sanitize sensitive data before displaying to terminal
        clean_command = PolicyValidator.redact_secrets(request.command)
        clean_reason = PolicyValidator.redact_secrets(request.reason)

        box_width = 50
        print("\n" + "-" * box_width, flush=True)
        print("           AI COMMAND APPROVAL REQUEST            ", flush=True)
        print("-" * box_width, flush=True)
        print(f"Command ID:      {request.command_id}", flush=True)
        print(f"Proposed Cmd:    {clean_command}", flush=True)
        print(f"Risk Level:      {request.risk.upper()}", flush=True)
        print(f"Reasoning:       {clean_reason}", flush=True)
        print(f"Policy Decision: {request.policy_decision}", flush=True)
        print(f"Target:          {request.target}", flush=True)
        print("-" * box_width, flush=True)

        try:
            print(f"Execute this command on target? [y/N] (Timeout in {int(timeout_s)}s): ", end="", flush=True)
            
            # Asynchronous user input with timeout
            loop = asyncio.get_event_loop()
            input_task = loop.run_in_executor(None, sys.stdin.readline)
            
            try:
                line = await asyncio.wait_for(input_task, timeout=timeout_s)
                choice = line.strip().lower()
                if choice in ["y", "yes"]:
                    logger.info(f"[{request.command_id}] Human Approval: APPROVED")
                    return ApprovalDecision.APPROVE
                else:
                    logger.info(f"[{request.command_id}] Human Approval: DENIED")
                    return ApprovalDecision.DENY
            except asyncio.TimeoutError:
                print("\n[APPROVAL TIMEOUT] No response received within timeout period.", flush=True)
                logger.warning(f"[{request.command_id}] Human Approval: TIMEOUT")
                return ApprovalDecision.TIMEOUT

        except (KeyboardInterrupt, EOFError):
            print("\n[APPROVAL CANCELLED] Operation cancelled by user.", flush=True)
            logger.warning(f"[{request.command_id}] Human Approval: CANCEL")
            return ApprovalDecision.CANCEL


# Mock Approval Providers for Automated Testing
class AlwaysApproveProvider(ApprovalProvider):
    async def request_approval(
        self, request: ApprovalRequest, timeout_s: float = 60.0
    ) -> ApprovalDecision:
        logger.info(f"[{request.command_id}] AlwaysApproveProvider: APPROVED")
        return ApprovalDecision.APPROVE


class AlwaysDenyProvider(ApprovalProvider):
    async def request_approval(
        self, request: ApprovalRequest, timeout_s: float = 60.0
    ) -> ApprovalDecision:
        logger.info(f"[{request.command_id}] AlwaysDenyProvider: DENIED")
        return ApprovalDecision.DENY


class TimeoutApprovalProvider(ApprovalProvider):
    async def request_approval(
        self, request: ApprovalRequest, timeout_s: float = 60.0
    ) -> ApprovalDecision:
        logger.warning(f"[{request.command_id}] TimeoutApprovalProvider: TIMEOUT")
        return ApprovalDecision.TIMEOUT


class ScriptedApprovalProvider(ApprovalProvider):
    """Provides a predefined list of decisions for testing sequential turns."""

    def __init__(self, script: List[ApprovalDecision]):
        self.script = list(script)
        self.history: List[ApprovalDecision] = []

    async def request_approval(
        self, request: ApprovalRequest, timeout_s: float = 60.0
    ) -> ApprovalDecision:
        if self.script:
            decision = self.script.pop(0)
        else:
            decision = ApprovalDecision.DENY
        self.history.append(decision)
        logger.info(f"[{request.command_id}] ScriptedApprovalProvider: {decision}")
        return decision
