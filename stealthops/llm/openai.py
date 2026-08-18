import logging
from typing import Optional, Dict, Any

from stealthops.config import Settings, get_settings
from stealthops.llm.openai_compatible import OpenAICompatibleProvider

logger = logging.getLogger("stealthops.llm.openai")


class OpenAIProvider(OpenAICompatibleProvider):
    """LLM Provider for official OpenAI API endpoints using OPENAI_API_KEY and OPENAI_MODEL."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        settings = settings or get_settings()
        effective_key = api_key if api_key is not None else (settings.openai_api_key or settings.llm_api_key)
        effective_model = model or settings.openai_model or "gpt-4o"
        effective_base_url = base_url or settings.openai_base_url or "https://api.openai.com/v1"

        super().__init__(
            settings=settings,
            api_key=effective_key,
            model=effective_model,
            base_url=effective_base_url,
        )

    async def test_connection(self) -> Dict[str, Any]:
        res = await super().test_connection()
        res["provider"] = "openai"
        res["endpoint_category"] = "Official OpenAI Endpoint"
        return res
