import httpx
import pytest

from app.config import Settings
from app.llm.base import (
    LLMAuthenticationError,
    LLMProviderError,
    LLMTimeoutError,
)
from app.llm.openai_provider import OpenAIProvider


def make_config(**overrides) -> Settings:
    values = {
        "_env_file": None,
        "llm_provider": "openai",
        "llm_model": "test-model",
        "llm_api_key": "test-secret",
        "llm_base_url": "https://llm.example.test/v1",
    }
    values.update(overrides)
    return Settings(**values)


def test_generate_returns_provider_text() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url == "https://llm.example.test/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-secret"
        payload = {
            "choices": [{"message": {"content": "  Mocked response  "}}]
        }
        return httpx.Response(200, json=payload)

    provider = OpenAIProvider(
        config=make_config(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    assert provider.generate("System", "User") == "Mocked response"


def test_generate_maps_provider_timeout() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out", request=request)

    provider = OpenAIProvider(
        config=make_config(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(LLMTimeoutError):
        provider.generate("System", "User")


def test_generate_maps_authentication_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(401, json={"error": "invalid key"})

    provider = OpenAIProvider(
        config=make_config(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(LLMAuthenticationError):
        provider.generate("System", "User")


def test_generate_maps_unexpected_status() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="provider detail")

    provider = OpenAIProvider(
        config=make_config(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(LLMProviderError):
        provider.generate("System", "User")


def test_generate_rejects_missing_api_key() -> None:
    config = make_config(llm_api_key=None)

    with pytest.raises(LLMAuthenticationError):
        OpenAIProvider(config=config)


def test_generate_maps_invalid_provider_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": True})

    provider = OpenAIProvider(
        config=make_config(),
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    with pytest.raises(LLMProviderError, match="invalid response"):
        provider.generate("System", "User")
