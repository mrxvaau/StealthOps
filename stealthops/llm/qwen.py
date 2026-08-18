import json
import time
import logging
from typing import Dict, Any, Optional
import httpx
from pydantic import ValidationError

from stealthops.config import Settings, get_settings
from stealthops.llm.base import LLMProvider
from stealthops.llm.schemas import LLMContext, StructuredAction, ActionType

logger = logging.getLogger("stealthops.llm.qwen")


def parse_json_from_response(content: str) -> dict:
    """Extract JSON object from string, stripping markdown codeblocks if present."""
    if not content:
        raise ValueError("Empty response content from LLM.")

    cleaned = content.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        # Remove opening ```json or ```
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        # Remove closing ```
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    # Find first '{' and last '}' in case there's extra text wrapping
    start_idx = cleaned.find("{")
    end_idx = cleaned.rfind("}")
    if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
        cleaned = cleaned[start_idx : end_idx + 1]

    return json.loads(cleaned)


class QwenProvider(LLMProvider):
    """Qwen / OpenAI-compatible API Client implementing LLMProvider interface."""

    def __init__(self, settings: Optional[Settings] = None):
        self.settings = settings or get_settings()
        self.base_url = self.settings.llm_base_url.rstrip("/")
        self.api_key = self.settings.llm_api_key
        self.model = self.settings.llm_model
        self.timeout = float(self.settings.command_timeout_seconds)
        self._client: Optional[httpx.AsyncClient] = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            headers = {
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            }
            self._client = httpx.AsyncClient(
                base_url=self.base_url,
                headers=headers,
                timeout=self.timeout,
            )
        return self._client

    async def close(self):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
            self._client = None

    def _build_messages(self, context: LLMContext) -> list:
        json_instruction = """
You MUST respond with a single valid JSON object matching this schema:
{
  "action": "execute_command" | "request_user" | "complete" | "stop",
  "shell": "bash" | "cmd" | "powershell",
  "command": "<exact shell command>",
  "reason": "<explanation>",
  "risk": "low" | "medium" | "high",
  "expected_observation": "<what output is expected>",
  "completion_condition": "<condition satisfying objective>",
  "user_message": "<message if requesting user input or complete>"
}
Do not include any text, commentary, or markdown formatting outside the JSON object.
"""
        system_content = f"{context.system_prompt}\n\n{json_instruction}"

        # Construct prompt history
        user_content = f"OBJECTIVE: {context.user_objective}\n"
        user_content += f"ENVIRONMENT: {context.target_environment} ({context.current_shell})\n"
        user_content += f"AGENT MODE: {context.agent_mode}\n\n"

        if context.recent_history:
            user_content += "RECENT COMMAND HISTORY:\n"
            for item in context.recent_history[-5:]:  # keep recent context window small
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
            raise ValueError("LLM_API_KEY is not configured in environment or .env file.")

        client = self._get_client()
        messages = self._build_messages(context)

        # Try with response_format first, fallback without if provider rejects option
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

        start_time = time.time()
        for payload in payloads:
            for attempt in range(1, max_retries + 1):
                try:
                    response = await client.post("/chat/completions", json=payload)
                    response.raise_for_status()

                    duration_ms = int((time.time() - start_time) * 1000)
                    data = response.json()

                    usage = data.get("usage", {})
                    logger.info(
                        f"LLM response received from {self.model} in {duration_ms}ms. Tokens: {usage.get('total_tokens', 'N/A')}"
                    )

                    content = data["choices"][0]["message"]["content"]
                    raw_json = parse_json_from_response(content)

                    action = StructuredAction.model_validate(raw_json)
                    return action

                except (httpx.HTTPStatusError, httpx.HTTPError, json.JSONDecodeError, KeyError, ValidationError) as e:
                    last_exception = e
                    logger.warning(
                        f"LLM API request attempt {attempt}/{max_retries} with model {self.model} failed: {e}"
                    )
                    if attempt < max_retries:
                        time.sleep(0.5 * attempt)

        raise RuntimeError(
            f"Failed to generate structured action from LLM API after attempts. Error: {last_exception}"
        )

    async def test_connection(self) -> Dict[str, Any]:
        """Verify API key, connectivity, model availability, and structured output parsing."""
        if not self.api_key:
            return {
                "success": False,
                "error": "LLM_API_KEY environment variable is missing or empty.",
                "key_status": "NOT CONFIGURED",
            }

        key_status = "CONFIGURED"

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
                "model": self.model,
                "base_url": self.base_url,
                "key_status": key_status,
                "latency_ms": duration_ms,
                "parsed_action": action.model_dump(),
            }
        except Exception as e:
            duration_ms = int((time.time() - start_time) * 1000)
            return {
                "success": False,
                "model": self.model,
                "base_url": self.base_url,
                "key_status": key_status,
                "latency_ms": duration_ms,
                "error": str(e),
            }
