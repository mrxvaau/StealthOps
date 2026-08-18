import sys
import time
import logging
from typing import Optional, Dict, Any
from rich.console import Console

from stealthops.config import Settings, get_settings
from stealthops.agent.state import AgentState
from stealthops.agent.controller import AgentController
from stealthops.agent.context import ContextManager
from stealthops.agent.result import CommandIDGenerator
from stealthops.llm.base import LLMProvider
from stealthops.llm.schemas import ActionType, CommandResult
from stealthops.io.base import TargetAdapter
from stealthops.policy.validator import PolicyValidator, RiskLevel
from stealthops.policy.approval import (
    ApprovalMode,
    ApprovalDecision,
    ApprovalRequest,
    ApprovalProvider,
    InteractiveApprovalProvider,
    AlwaysApproveProvider,
)
from stealthops.safety.limits import SafetyLimits
from stealthops.session.manager import SessionManager
from stealthops.session.models import CommandLogRecord

logger = logging.getLogger("stealthops.agent.loop")
console = Console()


class AgentLoop:
    """Main autonomous execution loop for AI Operations Agent."""

    def __init__(
        self,
        objective: str,
        llm_provider: LLMProvider,
        target_adapter: TargetAdapter,
        settings: Optional[Settings] = None,
        dry_run: bool = False,
        mode: Optional[str] = None,
        approval_mode: Optional[str] = None,
        approval_provider: Optional[ApprovalProvider] = None,
    ):
        self.settings = settings or get_settings()
        self.mode = mode or self.settings.agent_mode
        self.approval_mode = approval_mode or self.settings.approval_mode
        self.objective = objective
        self.llm = llm_provider
        self.target = target_adapter
        self.dry_run = dry_run

        if approval_provider:
            self.approval_provider = approval_provider
        elif self.approval_mode == ApprovalMode.AUTO.value or not sys.stdin.isatty():
            self.approval_provider = AlwaysApproveProvider()
        else:
            self.approval_provider = InteractiveApprovalProvider()

        self.controller = AgentController()
        self.controller.dry_run = dry_run
        self.context_mgr = ContextManager(
            objective=objective, agent_mode=self.mode, target_env="linux"
        )
        self.id_gen = CommandIDGenerator()
        self.limits = SafetyLimits(self.settings)
        self.session_mgr = SessionManager(self.settings)

    def _trace(self, tag: str, message: str, color: str = "cyan"):
        console.print(f"[{color}][{tag}][/{color}] {message}")

    async def run(self) -> Dict[str, Any]:
        session = self.session_mgr.create_session(
            objective=self.objective, mode=self.mode
        )
        self.id_gen = CommandIDGenerator(session.session_id)
        self._trace("USER", f"Objective: {self.objective}", color="magenta")
        self._trace("AGENT", f"Session {session.session_id} active in '{self.mode}' mode (approval='{self.approval_mode}')", color="blue")

        await self.target.connect()
        self.controller.transition_to(AgentState.READY)

        final_result = {}

        try:
            while not self.controller.is_terminal():
                # 1. Check safety limits & guardrails
                limit_check = self.limits.check()
                if limit_check.exceeded:
                    self.controller.transition_to(AgentState.BLOCKED)
                    self._trace("LIMIT", f"Guardrail triggered: {limit_check.reason}", color="bold red")
                    final_result = {
                        "status": "BLOCKED",
                        "message": limit_check.reason,
                    }
                    break

                # 2. Build context for LLM
                self.controller.transition_to(AgentState.OBSERVING)
                context = self.context_mgr.build_context(
                    current_state=self.controller.state.value
                )

                # 3. Call LLM Provider
                self.controller.transition_to(AgentState.PLANNING)
                self.limits.record_llm_call()

                try:
                    action = await self.llm.generate_action(context)
                except Exception as e:
                    self._trace("LLM ERROR", f"LLM generation failed: {e}", color="bold red")
                    self.limits.record_command(success=False)
                    continue

                self._trace("LLM", f"Action: [bold]{action.action.value}[/bold] | Reason: {action.reason}", color="cyan")
                if action.command:
                    self._trace("LLM PROPOSAL", f"Command: [yellow]{action.command}[/yellow]", color="cyan")

                # Handle completion / stop / request_user actions
                if action.action == ActionType.COMPLETE:
                    self.controller.transition_to(AgentState.COMPLETED)
                    final_result = {
                        "status": "COMPLETED",
                        "message": action.user_message or action.reason,
                    }
                    break

                if action.action == ActionType.STOP:
                    self.controller.transition_to(AgentState.STOPPED)
                    final_result = {
                        "status": "STOPPED",
                        "message": action.user_message or action.reason,
                    }
                    break

                if action.action == ActionType.REQUEST_USER:
                    self.controller.transition_to(AgentState.WAITING_APPROVAL)
                    self._trace("AGENT", f"Requested user input: {action.user_message}", color="yellow")
                    final_result = {
                        "status": "WAITING_USER",
                        "message": action.user_message or action.reason,
                    }
                    break

                # 4. Validate action with Policy Engine (HARD SECURITY BOUNDARY)
                self.controller.transition_to(AgentState.VALIDATING)
                validation = PolicyValidator.validate_action(action, mode=self.mode)

                if not validation.allowed:
                    self._trace("POLICY", f"[bold red]BLOCKED[/bold red] - {validation.reason}", color="bold red")
                    self._trace("SECURITY", "ZERO BYTES SENT TO TARGET. Local policy boundary enforced.", color="bold yellow")
                    self.limits.record_command(success=False)

                    cmd_id = self.id_gen.next_id()
                    block_res = CommandResult(
                        command_id=cmd_id,
                        status="blocked",
                        shell=action.shell or "bash",
                        command=action.command or "",
                        stdout="",
                        stderr=validation.reason,
                        exit_code=126,
                        duration_ms=0,
                    )
                    self.context_mgr.add_result(block_res)
                    continue

                self._trace("POLICY", f"[bold green]ALLOW[/bold green] (Risk: {validation.risk.value.upper()})", color="green")

                # 5. Check Human Approval Gate if mode requires (HUMAN CONTROL BOUNDARY)
                needs_approval = False
                if self.approval_mode == ApprovalMode.ALWAYS.value:
                    needs_approval = True
                elif self.approval_mode == ApprovalMode.RISKY.value:
                    needs_approval = (validation.risk in [RiskLevel.MEDIUM, RiskLevel.HIGH])
                elif self.approval_mode == ApprovalMode.AUTO.value:
                    needs_approval = False

                if needs_approval:
                    self.controller.transition_to(AgentState.WAITING_APPROVAL)
                    cmd_id = self.id_gen.next_id()
                    req = ApprovalRequest(
                        command_id=cmd_id,
                        command=action.command,
                        risk=validation.risk.value,
                        reason=action.reason,
                        target="Remote USB Target",
                        policy_decision="ALLOW",
                    )
                    decision = await self.approval_provider.request_approval(req, timeout_s=30.0)

                    if decision != ApprovalDecision.APPROVE:
                        self._trace("APPROVAL GATE", f"[bold red]{decision.value.upper()}[/bold red] - Zero HID bytes transmitted.", color="bold red")

                        if decision == ApprovalDecision.DENY:
                            err_msg = "The proposed command was denied by the user."
                            exit_code = 130
                            status_str = "user_denied"
                        elif decision == ApprovalDecision.TIMEOUT:
                            err_msg = "The proposed command timed out waiting for human approval."
                            exit_code = 124
                            status_str = "approval_timeout"
                        else:
                            err_msg = "The approval request was cancelled by the user."
                            exit_code = 130
                            status_str = "user_cancelled"

                        denied_res = CommandResult(
                            command_id=cmd_id,
                            status=status_str,
                            shell=action.shell or "bash",
                            command=action.command,
                            stdout="",
                            stderr=err_msg,
                            exit_code=exit_code,
                            duration_ms=0,
                        )
                        self.context_mgr.add_result(denied_res)
                        self.limits.record_command(success=False)
                        continue

                # 6. Execute action on target adapter
                self.controller.transition_to(AgentState.EXECUTING)
                cmd_id = self.id_gen.next_id()

                if self.dry_run:
                    self._trace("DRY-RUN", f"Simulated execution: {action.command}", color="dim")
                    cmd_res = CommandResult(
                        command_id=cmd_id,
                        status="success",
                        shell=action.shell or "bash",
                        command=action.command,
                        stdout=f"[DRY-RUN SIMULATION for: {action.command}]",
                        stderr="",
                        exit_code=0,
                        duration_ms=5,
                    )
                else:
                    self._trace("USB HID", f"Sending keystrokes for [{cmd_id}]...", color="yellow")
                    self.controller.transition_to(AgentState.CAPTURING)
                    cmd_res = await self.target.execute_command(
                        command_id=cmd_id,
                        command=action.command,
                        shell=action.shell or "bash",
                        timeout_s=float(self.settings.command_timeout_seconds),
                    )
                    self._trace("ACM RETURN", f"Received stdout ({len(cmd_res.stdout)} bytes), exit_code={cmd_res.exit_code}", color="green")

                # 7. Log command result and update limits
                self.controller.transition_to(AgentState.ANALYZING)
                self.limits.record_command(success=(cmd_res.exit_code == 0))
                self.context_mgr.add_result(cmd_res)

                # Record in SQLite database session log
                log_rec = CommandLogRecord(
                    command_id=cmd_res.command_id,
                    session_id=session.session_id,
                    command=cmd_res.command,
                    shell=cmd_res.shell,
                    risk=validation.risk.value,
                    status=cmd_res.status,
                    stdout=cmd_res.stdout,
                    stderr=cmd_res.stderr,
                    exit_code=cmd_res.exit_code,
                    duration_ms=cmd_res.duration_ms,
                )
                self.session_mgr.log_command(log_rec)

        finally:
            await self.target.disconnect()
            self.session_mgr.update_session_status(
                session.session_id,
                self.controller.state.value,
                self.limits.command_count,
                self.limits.llm_call_count,
            )

        final_result["llm_call_count"] = self.limits.llm_call_count
        final_result["command_count"] = self.limits.command_count
        return final_result
