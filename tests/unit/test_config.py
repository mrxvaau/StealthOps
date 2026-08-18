import os
import pytest
from stealthops.config import Settings


def test_default_config():
    settings = Settings(LLM_API_KEY="test_key_123")
    assert settings.llm_provider == "qwen"
    assert settings.llm_model == "mistral-large"
    assert settings.agent_mode == "read_only"
    assert settings.max_commands == 100
    assert settings.llm_api_key == "test_key_123"


def test_ensure_data_dir(tmp_path):
    settings = Settings(DATA_DIR=str(tmp_path / "test_data"))
    data_dir = settings.ensure_data_dir()
    assert data_dir.exists()
    assert (data_dir / "logs").exists()
    assert (data_dir / "sessions").exists()
