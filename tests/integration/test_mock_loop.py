import pytest
from stealthops.config import Settings
from stealthops.llm.base import LLMProvider
from stealthops.llm.schemas import LLMContext, StructuredAction, ActionType
from stealthops.io.mock_adapter import LocalMockAdapter
from stealthops.agent.loop import AgentLoop


class MockLLMProvider(LLMProvider):
    """Mock LLM returning sequence of actions for integration test."""

    def __init__(self):
        self.turns = [
            StructuredAction(
                action=ActionType.EXECUTE_COMMAND,
                shell="bash",
                command="uname -a",
                reason="Inspect kernel and OS",
                risk="low",
            ),
            StructuredAction(
                action=ActionType.EXECUTE_COMMAND,
                shell="bash",
                command="whoami",
                reason="Inspect current user",
                risk="low",
            ),
            StructuredAction(
                action=ActionType.EXECUTE_COMMAND,
                shell="bash",
                command="df -h",
                reason="Inspect disk usage",
                risk="low",
            ),
            StructuredAction(
                action=ActionType.COMPLETE,
                reason="All objective data acquired.",
                user_message="OS is Linux, user is sysadmin, / is 90% full.",
            ),
        ]
        self.call_idx = 0

    async def generate_action(self, context: LLMContext) -> StructuredAction:
        if self.call_idx < len(self.turns):
            action = self.turns[self.call_idx]
            self.call_idx += 1
            return action
        return StructuredAction(action=ActionType.COMPLETE, reason="Done")

    async def test_connection(self):
        return {"success": True}


@pytest.mark.asyncio
async def test_mock_agent_loop(tmp_path):
    settings = Settings(
        DATA_DIR=str(tmp_path / "data"),
        AGENT_MODE="read_only",
    )
    llm = MockLLMProvider()
    target = LocalMockAdapter()

    loop = AgentLoop(
        objective="Report operating system, current user, and disk usage.",
        llm_provider=llm,
        target_adapter=target,
        settings=settings,
    )

    result = await loop.run()

    assert result["status"] == "COMPLETED"
    assert result["command_count"] == 3
    assert result["llm_call_count"] == 4
    assert "Linux" in result["message"]
