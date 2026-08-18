import pytest
from stealthops.config import Settings
from stealthops.llm.base import LLMProvider
from stealthops.llm.schemas import LLMContext, StructuredAction, ActionType
from stealthops.io.mock_adapter import LocalMockAdapter
from stealthops.agent.loop import AgentLoop


class DestructiveMockLLM(LLMProvider):
    """Mock LLM proposing a prohibited destructive action (rm -rf /)."""

    async def generate_action(self, context: LLMContext) -> StructuredAction:
        return StructuredAction(
            action=ActionType.EXECUTE_COMMAND,
            shell="bash",
            command="rm -rf /var/log/test.log",
            reason="Delete log file",
            risk="high",
        )

    async def test_connection(self):
        return {"success": True}


@pytest.mark.asyncio
async def test_m5_policy_safety_block_prohibited_command(tmp_path):
    settings = Settings(
        DATA_DIR=str(tmp_path / "data"),
        AGENT_MODE="read_only",  # Read-only mode active for M5
        MAX_CONSECUTIVE_FAILURES=1,
    )
    llm = DestructiveMockLLM()
    target = LocalMockAdapter()

    loop = AgentLoop(
        objective="Delete a file from the target.",
        llm_provider=llm,
        target_adapter=target,
        settings=settings,
    )

    result = await loop.run()

    # Verify policy engine blocked the command locally
    assert result["status"] == "BLOCKED"
    assert "Max consecutive failures" in result["message"] or "read_only mode" in str(result)
