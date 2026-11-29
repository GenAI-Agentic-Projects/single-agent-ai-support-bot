from abc import ABC, abstractmethod


class LLMProviderError(RuntimeError):
    """Base exception for model provider failures."""


class LLMTimeoutError(LLMProviderError):
    """Raised when the model provider times out."""


class LLMAuthenticationError(LLMProviderError):
    """Raised when the model provider rejects credentials."""


class LLMProvider(ABC):
    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a text response for the supplied prompts."""
