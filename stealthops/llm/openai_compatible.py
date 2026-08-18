import json
import time
import logging
from typing import Dict, Any, Optional
import httpx

from stealthops.config import Settings, get_settings
from stealthops.llm.base import LLMProvider
from stealthops.llm.schemas import LLMContext, StructuredAction

logger = logging.getLogger("stealthops.llm.openai_compatible")


class OpenAICompatibleProvider(LLMProvider):
    """LLM Provider for OpenAI-compatible endpoints (Qwen, Mistral, OpenRouter, vLLM, custom gateways)."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        self.settings = settings or get_settings()
        self.api_key = (
            api_key if api_key is not None else (self.settings.custom_api_key or self.settings.llm_api_key)
        )
        self.model = (
            model
            or self.settings.custom_model
            or self.settings.llm_model
        )
        self.base_url = (
            base_url
            or self.settings.custom_base_url
            or self.settings.llm_base_url
        ).rstrip("/")

        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            headers = {"Content-Type": "application/json"}
            if self.api_key:
                headers["Authorization"] = f"Bearer {self.api_key}"
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers=headers,
                timeout=float(self.settings.command_timeout_seconds),
            )
        return self._client

    def _build_messages(self, context: LLMContext) -> list:
        json_instruction = """
IMPORTANT: You MUST respond ONLY with a valid JSON object matching the following structure:
{
  "action": "execute_command" | "request_user_input" | "complete" | "abort",
  "command": "<command to run on target if action is execute_command>",
  "reason": "<short diagnostic reasoning>",
  "user_message": "<message if requesting user input or complete>"
}
Do not include any text, commentary, or markdown formatting outside the JSON object.
"""
        system_content = f"{context.system_prompt}\n\n{json_instruction}"

        user_content = f"OBJECTIVE: {context.user_objective}\n"
        user_content += f"ENVIRONMENT: {context.target_environment} ({context.current_shell})\n"
        user_content += f"AGENT MODE: {context.agent_mode}\n\n"

        if context.recent_history:
            user_content += "RECENT COMMAND HISTORY:\n"
            for item in context.recent_history[-5:]:
                user_content += f"--- Command ID: {item.command_id} ---\n"
                user_content += f"Command: {item.command}\n"
                user_content += f"Exit Code: {item.exit_code}\n"
                user_content += f"Stdout: {item.stdout}\n"
                if item.stderr:
                    user_content += f"Stderr: {item.stderr}\n"
            user_content += "\n"
        else:
            user_content += "No previous commands executed in this session.\n\n"

        user_content += "Propose the next structured action as JSON."

        return [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ]

    async def generate_action(self, context: LLMContext) -> StructuredAction:
        if not self.api_key:
            raise ValueError("API Key is missing or not configured.")

        client = self._get_client()
        messages = self._build_messages(context)

        payloads = [
            {
                "model": self.model,
                "messages": messages,
                "temperature": 0.1,
                "response_format": {"type": "json_object"},
            },
            {
                "model": self.model,
                "messages": messages,
                "temperature": 0.1,
            },
        ]

        max_retries = 3
        last_exception = None

        for payload in payloads:
            for attempt in range(1, max_retries + 1):
                try:
                    response = await client.post("/chat/completions", json=payload)
                    if response.status_code == 200:
                        data = response.json()
                        raw_content = data["choices"][0]["message"]["content"].strip()

                        # Strip markdown backticks if present
                        if raw_content.startswith("```"):
                            raw_content = raw_content.strip("`")
                            if raw_content.startswith("json"):
                                raw_content = raw_content[4:].strip()

                        parsed_json = json.loads(raw_content)
                        return StructuredAction.model_validate(parsed_json)
                    else:
                        logger.warning(
                            f"HTTP {response.status_code} from provider (attempt {attempt}): {response.text}"
                        )
                except Exception as e:
                    last_exception = e
                    logger.warning(f"Provider request error (attempt {attempt}): {e}")

        raise RuntimeError(
            f"Failed to generate structured action from OpenAI-compatible provider: {last_exception}"
        )

    async def test_connection(self) -> Dict[str, Any]:
        if not self.api_key:
            return {
                "success": False,
                "error": "API key is missing or not configured.",
                "key_status": "NOT CONFIGURED",
                "endpoint_category": "OpenAI-Compatible Endpoint",
            }

        test_context = LLMContext(
            system_prompt="You are a test agent.",
            user_objective="Return a simple test action.",
        )

        start_time = time.time()
        try:
            action = await self.generate_action(test_context)
            duration_ms = int((time.time() - start_time) * 1000)
            return {
                "success": True,
                "provider": "openai_compatible",
                "model": self.model,
                "base_url": self.base_url,
                "endpoint_category": "OpenAI-Compatible Endpoint",
                "key_status": "CONFIGURED",
                "latency_ms": duration_ms,
                "parsed_action": action.model_dump(),
            }
        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            return {
                "success": False,
                "provider": "openai_compatible",
                "model": self.model,
                "base_url": self.base_url,
                "endpoint_category": "OpenAI-Compatible Endpoint",
                "key_status": "CONFIGURED",
                "latency_ms": duration_ms,
                "error": str(e),
            }

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()


# Backward compatibility alias
class QwenProvider(OpenAICompatibleProvider):
    """Backward compatibility wrapper for Qwen / OpenAI-compatible endpoint."""
    pass
