import pytest
from stealthops.config import Settings
from stealthops.llm.factory import get_llm_provider
from stealthops.llm.openai import OpenAIProvider
from stealthops.llm.anthropic import AnthropicProvider
from stealthops.llm.openai_compatible import OpenAICompatibleProvider, QwenProvider
from stealthops.llm.schemas import StructuredAction, ActionType


def test_factory_openai_provider(tmp_path):
    settings = Settings(
        DATA_DIR=str(tmp_path / "data"),
        LLM_PROVIDER="openai",
        OPENAI_API_KEY="sk-test-openai-key",
        OPENAI_MODEL="gpt-4o",
    )
    provider = get_llm_provider(settings)
    assert isinstance(provider, OpenAIProvider)
    assert provider.model == "gpt-4o"
    assert provider.api_key == "sk-test-openai-key"


def test_factory_anthropic_provider(tmp_path):
    settings = Settings(
        DATA_DIR=str(tmp_path / "data"),
        LLM_PROVIDER="anthropic",
        ANTHROPIC_API_KEY="sk-ant-test-key",
        ANTHROPIC_MODEL="claude-3-5-sonnet-20241022",
    )
    provider = get_llm_provider(settings)
    assert isinstance(provider, AnthropicProvider)
    assert provider.model == "claude-3-5-sonnet-20241022"
    assert provider.api_key == "sk-ant-test-key"


def test_factory_openai_compatible_provider(tmp_path):
    settings = Settings(
        DATA_DIR=str(tmp_path / "data"),
        LLM_PROVIDER="openai_compatible",
        CUSTOM_API_KEY="sk-custom-key",
        CUSTOM_MODEL="mistral-large",
        CUSTOM_BASE_URL="https://api.example.com/v1",
    )
    provider = get_llm_provider(settings)
    assert isinstance(provider, OpenAICompatibleProvider)
    assert provider.model == "mistral-large"
    assert provider.api_key == "sk-custom-key"
    assert provider.base_url == "https://api.example.com/v1"


def test_factory_qwen_backward_compatibility(tmp_path):
    settings = Settings(
        DATA_DIR=str(tmp_path / "data"),
        LLM_PROVIDER="qwen",
        LLM_API_KEY="sk-qwen-legacy-key",
        LLM_MODEL="mistral-large",
    )
    provider = get_llm_provider(settings)
    assert isinstance(provider, OpenAICompatibleProvider)
    assert provider.api_key == "sk-qwen-legacy-key"


def test_factory_unknown_provider_fallback(tmp_path):
    settings = Settings(
        DATA_DIR=str(tmp_path / "data"),
        LLM_PROVIDER="unknown_provider_xyz",
    )
    provider = get_llm_provider(settings)
    assert isinstance(provider, OpenAICompatibleProvider)


@pytest.mark.asyncio
async def test_provider_test_connection_key_status_masking(tmp_path):
    settings = Settings(
        DATA_DIR=str(tmp_path / "data"),
        LLM_PROVIDER="openai",
        OPENAI_API_KEY="",
        LLM_API_KEY="",
    )
    provider = get_llm_provider(settings)
    res = await provider.test_connection()
    assert res["success"] is False
    assert res["key_status"] == "NOT CONFIGURED"
    assert "sk-" not in str(res)


def test_structured_action_normalization():
    raw_data = {
        "action": "execute_command",
        "command": "uname -a",
        "reason": "Test reasoning",
        "user_message": None,
    }
    action = StructuredAction.model_validate(raw_data)
    assert action.action == ActionType.EXECUTE_COMMAND
    assert action.command == "uname -a"
