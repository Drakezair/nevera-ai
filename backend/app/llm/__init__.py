from app.config import Settings
from app.llm.base import LLMBadOutput, LLMClient, LLMError, LLMResult, LLMUnavailable


def build_client(settings: Settings) -> LLMClient:
    if settings.llm_mode == "mock":
        from app.llm.mock import MockClient

        return MockClient(settings)
    from app.llm.ollama import OllamaClient

    return OllamaClient(settings)


__all__ = ["LLMBadOutput", "LLMClient", "LLMError", "LLMResult", "LLMUnavailable", "build_client"]
