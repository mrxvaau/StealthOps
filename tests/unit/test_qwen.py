import pytest
from stealthops.config import Settings
from stealthops.llm.qwen import QwenProvider
from stealthops.llm.schemas import LLMContext


def test_qwen_provider_init():
    settings = Settings(LLM_API_KEY="test_key_123", LLM_MODEL="qwen-plus")
    provider = QwenProvider(settings)
    assert provider.api_key == "test_key_123"
    assert provider.model == "qwen-plus"


def test_build_messages():
    settings = Settings(LLM_API_KEY="test_key_123")
    provider = QwenProvider(settings)

    context = LLMContext(
        system_prompt="Test System Prompt",
        user_objective="Report operating system",
        target_environment="linux",
    )

    messages = provider._build_messages(context)
    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert "Test System Prompt" in messages[0]["content"]
    assert messages[1]["role"] == "user"
    assert "OBJECTIVE: Report operating system" in messages[1]["content"]
