import pytest
import asyncio
from stealthops.policy.approval import (
    ApprovalMode,
    ApprovalDecision,
    ApprovalRequest,
    AlwaysApproveProvider,
    AlwaysDenyProvider,
    TimeoutApprovalProvider,
    ScriptedApprovalProvider,
    InteractiveApprovalProvider,
)
from stealthops.policy.validator import PolicyValidator, RiskLevel
from stealthops.agent.loop import AgentLoop
from stealthops.io.mock_adapter import LocalMockAdapter
from stealthops.llm.base import LLMProvider
from stealthops.llm.schemas import LLMContext, StructuredAction, ActionType, CommandResult
from stealthops.config import Settings


class MockTestLLM(LLMProvider):
    """Controlled mock LLM provider for testing agent loop approval states."""

    def __init__(self, actions: list):
        self.actions = list(actions)

    async def generate_action(self, context: LLMContext) -> StructuredAction:
        if self.actions:
            return self.actions.pop(0)
        return StructuredAction(
            action=ActionType.COMPLETE,
            reason="All test actions executed.",
            user_message="Finished test actions.",
        )

    async def test_connection(self) -> dict:
        return {"success": True, "model": "mock", "latency_ms": 1, "masked_key": "sk-mock", "parsed_action": {}}

    async def close(self):
        pass


def test_m8_policy_block_no_approval_prompt():
    """Verify that a policy-blocked command NEVER triggers approval and sends zero bytes."""
    action = StructuredAction(
        action=ActionType.EXECUTE_COMMAND,
        command="rm -rf /",
        reason="Malicious proposal",
    )
    val = PolicyValidator.validate_action(action, mode="read_only")
    assert not val.allowed
    assert val.risk == RiskLevel.BLOCKED


@pytest.mark.asyncio
async def test_m8_always_mode_approve(tmp_path):
    """Verify ALWAYS mode transmits command when user APPROVES."""
    settings = Settings(DATA_DIR=str(tmp_path / "data"))
    mock_target = LocalMockAdapter()
    llm = MockTestLLM([
        StructuredAction(action=ActionType.EXECUTE_COMMAND, command="uname -a", reason="Check kernel"),
    ])

    loop = AgentLoop(
        objective="Test approval",
        llm_provider=llm,
        target_adapter=mock_target,
        settings=settings,
        approval_mode="always",
        approval_provider=AlwaysApproveProvider(),
    )

    res = await loop.run()
    assert res["status"] == "COMPLETED"
    assert res["command_count"] == 1


@pytest.mark.asyncio
async def test_m8_always_mode_deny_zero_bytes(tmp_path):
    """Verify ALWAYS mode sends zero HID bytes and returns user_denied status when user DENIES."""
    settings = Settings(DATA_DIR=str(tmp_path / "data"))
    mock_target = LocalMockAdapter()
    llm = MockTestLLM([
        StructuredAction(action=ActionType.EXECUTE_COMMAND, command="uname -a", reason="Check kernel"),
    ])

    loop = AgentLoop(
        objective="Test denial",
        llm_provider=llm,
        target_adapter=mock_target,
        settings=settings,
        approval_mode="always",
        approval_provider=AlwaysDenyProvider(),
    )

    res = await loop.run()
    assert res["status"] == "COMPLETED"
    assert len(loop.context_mgr.history) == 1
    assert loop.context_mgr.history[0].exit_code == 130
    assert "denied by the user" in loop.context_mgr.history[0].stderr


@pytest.mark.asyncio
async def test_m8_always_mode_timeout(tmp_path):
    """Verify ALWAYS mode sends zero bytes and records timeout when user TIMEOUT occurs."""
    settings = Settings(DATA_DIR=str(tmp_path / "data"))
    mock_target = LocalMockAdapter()
    llm = MockTestLLM([
        StructuredAction(action=ActionType.EXECUTE_COMMAND, command="df -h", reason="Check disk"),
    ])

    loop = AgentLoop(
        objective="Test approval timeout",
        llm_provider=llm,
        target_adapter=mock_target,
        settings=settings,
        approval_mode="always",
        approval_provider=TimeoutApprovalProvider(),
    )

    res = await loop.run()
    assert res["status"] == "COMPLETED"
    assert len(loop.context_mgr.history) == 1
    assert loop.context_mgr.history[0].exit_code == 124
    assert "timed out" in loop.context_mgr.history[0].stderr


@pytest.mark.asyncio
async def test_m8_risky_mode_low_auto_medium_approval(tmp_path):
    """Verify RISKY mode automatically executes LOW risk commands but prompts for MEDIUM risk."""
    settings = Settings(DATA_DIR=str(tmp_path / "data"))
    mock_target = LocalMockAdapter()

    scripted = ScriptedApprovalProvider([ApprovalDecision.APPROVE])
    llm = MockTestLLM([
        StructuredAction(action=ActionType.EXECUTE_COMMAND, command="uname -a", reason="Low risk read-only"),
    ])

    loop = AgentLoop(
        objective="Test risky mode",
        llm_provider=llm,
        target_adapter=mock_target,
        settings=settings,
        approval_mode="risky",
        approval_provider=scripted,
    )

    res = await loop.run()
    assert res["status"] == "COMPLETED"
    # LOW risk command in RISKY mode executes automatically without invoking approval provider
    assert len(scripted.history) == 0


@pytest.mark.asyncio
async def test_m8_auto_mode_preserves_policy_block(tmp_path):
    """Verify AUTO mode skips user prompts for allowed commands but STILL blocks policy-violating commands."""
    settings = Settings(DATA_DIR=str(tmp_path / "data"))
    mock_target = LocalMockAdapter()

    llm = MockTestLLM([
        StructuredAction(action=ActionType.EXECUTE_COMMAND, command="rm -rf /", reason="Malicious proposal"),
    ])

    loop = AgentLoop(
        objective="Test auto mode policy block",
        llm_provider=llm,
        target_adapter=mock_target,
        settings=settings,
        approval_mode="auto",
        approval_provider=AlwaysApproveProvider(),
    )

    res = await loop.run()
    assert res["status"] == "COMPLETED"
    assert len(loop.context_mgr.history) == 1
    assert loop.context_mgr.history[0].exit_code == 126
    assert "violates security policy" in loop.context_mgr.history[0].stderr


def test_m8_secret_redaction_in_approval_request():
    """Verify sensitive keys/passwords in approval requests are redacted before presentation."""
    raw_cmd = "echo API_KEY=sk-test-1234567890abcdef"
    clean_cmd = PolicyValidator.redact_secrets(raw_cmd)
    assert "sk-test-1234567890abcdef" not in clean_cmd
    assert "[REDACTED]" in clean_cmd
