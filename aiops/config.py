from pathlib import Path
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """System configuration loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # LLM Settings
    llm_provider: str = Field(default="openai_compatible", alias="LLM_PROVIDER")
    llm_model: str = Field(default="mistral-large", alias="LLM_MODEL")
    llm_base_url: str = Field(
        default="https://api.openai.com/v1",
        alias="LLM_BASE_URL",
    )
    llm_api_key: str = Field(default="", alias="LLM_API_KEY")

    # OpenAI Specific Settings
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o", alias="OPENAI_MODEL")
    openai_base_url: str = Field(default="https://api.openai.com/v1", alias="OPENAI_BASE_URL")

    # Anthropic Specific Settings
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    anthropic_model: str = Field(default="claude-3-5-sonnet-20241022", alias="ANTHROPIC_MODEL")
    anthropic_base_url: str = Field(default="https://api.anthropic.com", alias="ANTHROPIC_BASE_URL")

    # OpenAI-Compatible / Custom Endpoint Settings
    custom_api_key: str = Field(default="", alias="CUSTOM_API_KEY")
    custom_model: str = Field(default="", alias="CUSTOM_MODEL")
    custom_base_url: str = Field(default="", alias="CUSTOM_BASE_URL")

    # Agent Mode Settings
    agent_mode: str = Field(default="read_only", alias="AGENT_MODE")
    approval_mode: str = Field(default="always", alias="APPROVAL_MODE")
    default_shell: str = Field(default="bash", alias="DEFAULT_SHELL")

    # Execution Guardrails
    max_commands: int = Field(default=100, alias="MAX_COMMANDS")
    max_runtime_seconds: int = Field(default=1800, alias="MAX_RUNTIME_SECONDS")
    max_consecutive_failures: int = Field(
        default=3, alias="MAX_CONSECUTIVE_FAILURES"
    )
    max_llm_calls: int = Field(default=100, alias="MAX_LLM_CALLS")
    command_timeout_seconds: int = Field(
        default=30, alias="COMMAND_TIMEOUT_SECONDS"
    )

    # Logging & Paths
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    data_dir: str = Field(default="./data", alias="DATA_DIR")

    def ensure_data_dir(self) -> Path:
        """Ensure the data directory and subdirectories exist."""
        path = Path(self.data_dir)
        path.mkdir(parents=True, exist_ok=True)
        (path / "logs").mkdir(parents=True, exist_ok=True)
        (path / "sessions").mkdir(parents=True, exist_ok=True)
        return path


_settings_instance: Optional[Settings] = None


def get_settings() -> Settings:
    """Get singleton configuration instance."""
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = Settings()
    return _settings_instance
