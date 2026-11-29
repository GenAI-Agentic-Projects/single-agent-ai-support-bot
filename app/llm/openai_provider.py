from typing import Any

import httpx

from app.config import Settings, settings
from app.llm.base import (
    LLMAuthenticationError,
    LLMProvider,
    LLMProviderError,
    LLMTimeoutError,
)


class OpenAIProvider(LLMProvider):
    def __init__(
        self,
        config: Settings | None = None,
        http_client: httpx.Client | None = None,
    ) -> None:
        resolved_config = config or settings
        if resolved_config.llm_provider.casefold() != "openai":
            raise ValueError("OpenAIProvider requires LLM_PROVIDER=openai")
        if resolved_config.llm_api_key is None:
            raise LLMAuthenticationError("LLM API key is not configured")

        self._model = resolved_config.llm_model.strip()
        self._temperature = resolved_config.llm_temperature
        self._max_output_tokens = resolved_config.llm_max_output_tokens
        self._base_url = resolved_config.llm_base_url.rstrip("/")
        self._api_key = resolved_config.llm_api_key.get_secret_value()

        if not self._model:
            raise ValueError("LLM_MODEL must not be blank")
        if not 0.0 <= self._temperature <= 2.0:
            raise ValueError("LLM_TEMPERATURE must be between 0.0 and 2.0")
        if not 1 <= self._max_output_tokens <= 4096:
            raise ValueError("LLM_MAX_OUTPUT_TOKENS must be between 1 and 4096")

        self._http = http_client or httpx.Client(
            timeout=httpx.Timeout(
                resolved_config.llm_timeout_seconds,
                connect=resolved_config.llm_timeout_seconds,
            )
        )

    def generate(self, system_prompt: str, user_prompt: str) -> str:
        if not system_prompt.strip():
            raise ValueError("system_prompt must not be blank")
        if not user_prompt.strip():
            raise ValueError("user_prompt must not be blank")

        try:
            response = self._http.post(
                f"{self._base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    "temperature": self._temperature,
                    "max_tokens": self._max_output_tokens,
                },
            )
        except httpx.TimeoutException as error:
            raise LLMTimeoutError("LLM provider request timed out") from error
        except httpx.RequestError as error:
            raise LLMProviderError("LLM provider network request failed") from error

        if response.status_code in {401, 403}:
            raise LLMAuthenticationError("LLM provider rejected credentials")
        if not response.is_success:
            raise LLMProviderError("LLM provider returned an unexpected error")

        try:
            payload: Any = response.json()
            content = payload["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise LLMProviderError("LLM provider returned an invalid response") from error

        if not isinstance(content, str) or not content.strip():
            raise LLMProviderError("LLM provider returned no text")

        return content.strip()
