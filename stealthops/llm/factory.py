import logging
from typing import Optional, Dict, Type

from stealthops.config import Settings, get_settings
from stealthops.llm.base import LLMProvider
from stealthops.llm.openai import OpenAIProvider
from stealthops.llm.anthropic import AnthropicProvider
from stealthops.llm.openai_compatible import OpenAICompatibleProvider, QwenProvider

logger = logging.getLogger("stealthops.llm.factory")

_PROVIDER_REGISTRY: Dict[str, Type[LLMProvider]] = {
    "openai": OpenAIProvider,
    "openai_sdk": OpenAIProvider,
    "anthropic": AnthropicProvider,
    "claude": AnthropicProvider,
    "openai_compatible": OpenAICompatibleProvider,
    "openai-compatible": OpenAICompatibleProvider,
    "custom": OpenAICompatibleProvider,
    "qwen": QwenProvider,
}


def get_llm_provider(settings: Optional[Settings] = None) -> LLMProvider:
    """Factory function returning configured LLMProvider instance based on active Settings."""
    settings = settings or get_settings()
    provider_name = settings.llm_provider.lower().strip()

    provider_class = _PROVIDER_REGISTRY.get(provider_name)
    if not provider_class:
        logger.warning(
            f"Unknown LLM provider '{provider_name}'. Falling back to OpenAICompatibleProvider."
        )
        return OpenAICompatibleProvider(settings=settings)

    logger.info(f"Instantiating LLM provider '{provider_name}' -> {provider_class.__name__}")
    return provider_class(settings=settings)
