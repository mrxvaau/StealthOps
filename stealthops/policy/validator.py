import re
import shlex
from dataclasses import dataclass
from typing import List, Tuple
from stealthops.policy.risk import RiskLevel
from stealthops.policy.rules import (
    LOW_RISK_LINUX,
    LOW_RISK_CMD,
    LOW_RISK_POWERSHELL,
    BLOCKED_PATTERNS,
    SECRET_PATTERNS,
)
from stealthops.llm.schemas import StructuredAction, ActionType


@dataclass
class ValidationResult:
    allowed: bool
    risk: RiskLevel
    requires_approval: bool = False
    reason: str = ""


class PolicyValidator:
    """Shell-aware local security policy engine and risk classifier."""

    @staticmethod
    def tokenize_command(command: str) -> List[str]:
        """Split command string handling operators, pipes, command substitution, and sub-commands."""
        tokens = re.split(r"(&&|\|\||;|\||>>|>)", command)
        cleaned = []
        for t in tokens:
            t_str = t.strip()
            if not t_str:
                continue
            # Extract nested sub-commands inside $(...)
            sub_exprs = re.findall(r"\$\((.*?)\)", t_str)
            for sub in sub_exprs:
                cleaned.append(sub.strip())
            # Extract nested sub-commands inside backticks `...`
            backtick_exprs = re.findall(r"`(.*?)`", t_str)
            for sub in backtick_exprs:
                cleaned.append(sub.strip())

            # Extract sub-commands passed via quotes to sh -c, bash -c, eval, exec
            quote_exprs = re.findall(r"['\"]([^'\"]+)['\"]", t_str)
            for q in quote_exprs:
                cleaned.append(q.strip())

            cleaned.append(t_str)

        return cleaned

    @classmethod
    def classify_command(cls, command: str, shell: str = "bash") -> RiskLevel:
        if not command or not command.strip():
            return RiskLevel.LOW

        cmd_str = command.strip().lower()

        # Check explicit blocked patterns
        for pattern in BLOCKED_PATTERNS:
            if pattern in cmd_str:
                return RiskLevel.BLOCKED

        # Tokenize subcommands split by ;, &&, ||, |, $(), ``
        sub_cmds = cls.tokenize_command(cmd_str)

        all_low_risk = True

        for sub in sub_cmds:
            if sub in (";", "&&", "||", "|", ">", ">>"):
                continue

            # Check explicit blocked patterns within each sub-command
            for pattern in BLOCKED_PATTERNS:
                if pattern in sub:
                    return RiskLevel.BLOCKED

            # Extract base binary/command name
            # Remove leading symbols e.g. $(rm -> rm
            sub_clean = re.sub(r"^[\$\(`\s]+", "", sub).strip()
            parts = sub_clean.split()
            if not parts:
                continue

            base_cmd = parts[0]
            # Strip path if full path provided e.g. /usr/bin/df -> df
            base_cmd_name = base_cmd.split("/")[-1].split("\\")[-1]

            if shell == "bash":
                if base_cmd_name not in LOW_RISK_LINUX:
                    all_low_risk = False
            elif shell == "cmd":
                if base_cmd_name not in LOW_RISK_CMD:
                    all_low_risk = False
            elif shell == "powershell":
                if base_cmd_name not in LOW_RISK_POWERSHELL:
                    all_low_risk = False

        if all_low_risk:
            return RiskLevel.LOW

        # Default to MEDIUM if not explicitly low or blocked
        return RiskLevel.MEDIUM

    @classmethod
    def validate_action(
        cls, action: StructuredAction, mode: str = "read_only"
    ) -> ValidationResult:
        if action.action == ActionType.STOP or action.action == ActionType.COMPLETE:
            return ValidationResult(allowed=True, risk=RiskLevel.LOW)

        if action.action == ActionType.REQUEST_USER:
            return ValidationResult(allowed=True, risk=RiskLevel.LOW)

        if action.action == ActionType.EXECUTE_COMMAND:
            if not action.command:
                return ValidationResult(
                    allowed=False,
                    risk=RiskLevel.BLOCKED,
                    reason="execute_command action specified without a command string.",
                )

            risk = cls.classify_command(action.command, shell=action.shell or "bash")

            if risk == RiskLevel.BLOCKED:
                return ValidationResult(
                    allowed=False,
                    risk=RiskLevel.BLOCKED,
                    reason=f"Command '{action.command}' violates security policy (BLOCKED).",
                )

            if mode == "read_only":
                if risk == RiskLevel.LOW:
                    return ValidationResult(allowed=True, risk=RiskLevel.LOW)
                else:
                    return ValidationResult(
                        allowed=False,
                        risk=risk,
                        reason=f"Command '{action.command}' classified as {risk.value.upper()} but agent is in read_only mode.",
                    )

            elif mode == "approval":
                if risk == RiskLevel.LOW:
                    return ValidationResult(allowed=True, risk=RiskLevel.LOW)
                else:
                    return ValidationResult(
                        allowed=True,
                        risk=risk,
                        requires_approval=True,
                        reason=f"Command classified as {risk.value.upper()}, requiring user approval.",
                    )

            elif mode == "autonomous":
                if risk in (RiskLevel.LOW, RiskLevel.MEDIUM):
                    return ValidationResult(allowed=True, risk=risk)
                else:
                    return ValidationResult(
                        allowed=True,
                        risk=risk,
                        requires_approval=True,
                        reason="HIGH risk actions in autonomous mode still require manual confirmation.",
                    )

        return ValidationResult(
            allowed=False,
            risk=RiskLevel.BLOCKED,
            reason=f"Unknown action type: {action.action}",
        )

    @staticmethod
    def redact_secrets(text: str) -> str:
        """Replace obvious credentials, API keys, and tokens with [REDACTED]."""
        if not text:
            return ""

        redacted = text
        for pattern in SECRET_PATTERNS:
            redacted = re.sub(pattern, r"\1=[REDACTED]", redacted)
        return redacted

    @staticmethod
    def sanitize_target_output(output: str) -> str:
        """Redact secrets and add clear context tags for LLM prompt injection defense."""
        if not output:
            return ""

        redacted = PolicyValidator.redact_secrets(output)
        return f"[OBSERVATION - UNTRUSTED TARGET DATA BEGIN]\n{redacted}\n[OBSERVATION - UNTRUSTED TARGET DATA END]"
