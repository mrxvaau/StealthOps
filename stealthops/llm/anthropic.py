import json
import time
import logging
from typing import Dict, Any, Optional
import httpx

from stealthops.config import Settings, get_settings
from stealthops.llm.base import LLMProvider
from stealthops.llm.schemas import LLMContext, StructuredAction

logger = logging.getLogger("stealthops.llm.anthropic")


class AnthropicProvider(LLMProvider):
    """LLM Provider for Anthropic Messages API (Claude 3 / 3.5 models)."""

    def __init__(
        self,
        settings: Optional[Settings] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        self.settings = settings or get_settings()
        self.api_key = (
            api_key if api_key is not None else (self.settings.anthropic_api_key or self.settings.llm_api_key)
        )
        self.model = (
            model
            or self.settings.anthropic_model
            or "claude-3-5-sonnet-20241022"
        )
        self.base_url = (
            base_url
            or self.settings.anthropic_base_url
            or "https://api.anthropic.com"
        ).rstrip("/")

        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            headers = {
                "Content-Type": "application/json",
                "x-api-key": self.api_key or "",
                "anthropic-version": "2023-06-01",
            }
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers=headers,
                timeout=float(self.settings.command_timeout_seconds),
            )
        return self._client

    def _build_prompt(self, context: LLMContext) -> tuple:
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
        system_prompt = f"{context.system_prompt}\n\n{json_instruction}"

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

        return system_prompt, [{"role": "user", "content": user_content}]

    async def generate_action(self, context: LLMContext) -> StructuredAction:
        if not self.api_key:
            raise ValueError("ANTHROPIC_API_KEY is not configured.")

        client = self._get_client()
        system_prompt, messages = self._build_prompt(context)

        payload = {
            "model": self.model,
            "max_tokens": 1024,
            "system": system_prompt,
            "messages": messages,
            "temperature": 0.1,
        }

        max_retries = 3
        last_exception = None

        for attempt in range(1, max_retries + 1):
            try:
                response = await client.post("/v1/messages", json=payload)
                if response.status_code == 200:
                    data = response.json()
                    raw_content = data["content"][0]["text"].strip()

                    # Strip markdown backticks
                    if raw_content.startswith("```"):
                        raw_content = raw_content.strip("`")
                        if raw_content.startswith("json"):
                            raw_content = raw_content[4:].strip()

                    parsed_json = json.loads(raw_content)
                    return StructuredAction.model_validate(parsed_json)
                else:
                    logger.warning(
                        f"HTTP {response.status_code} from Anthropic (attempt {attempt}): {response.text}"
                    )
            except Exception as e:
                last_exception = e
                logger.warning(f"Anthropic request error (attempt {attempt}): {e}")

        raise RuntimeError(
            f"Failed to generate structured action from Anthropic provider: {last_exception}"
        )

    async def test_connection(self) -> Dict[str, Any]:
        if not self.api_key:
            return {
                "success": False,
                "provider": "anthropic",
                "error": "ANTHROPIC_API_KEY is missing or not configured.",
                "key_status": "NOT CONFIGURED",
                "endpoint_category": "Official Anthropic Endpoint",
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
                "provider": "anthropic",
                "model": self.model,
                "base_url": self.base_url,
                "endpoint_category": "Official Anthropic Endpoint",
                "key_status": "CONFIGURED",
                "latency_ms": duration_ms,
                "parsed_action": action.model_dump(),
            }
        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            return {
                "success": False,
                "provider": "anthropic",
                "model": self.model,
                "base_url": self.base_url,
                "endpoint_category": "Official Anthropic Endpoint",
                "key_status": "CONFIGURED",
                "latency_ms": duration_ms,
                "error": str(e),
            }

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
