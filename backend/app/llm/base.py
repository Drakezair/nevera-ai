"""LLM client interface and errors."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

from app.schemas import LLMMetrics, Preferences, RecipesLLM, VisionLLM


class LLMError(Exception):
    """Base LLM error."""


class LLMUnavailable(LLMError):
    """Ollama unreachable, timed out or missing the model."""


class LLMBadOutput(LLMError):
    """The model answered with JSON that does not match the schema."""


@dataclass
class LLMResult[T]:
    data: T
    metrics: LLMMetrics


class LLMClient(ABC):
    mode: str

    @abstractmethod
    async def detect_ingredients(self, jpeg: bytes) -> LLMResult[VisionLLM]: ...

    @abstractmethod
    async def generate_recipes(
        self, ingredients: list[str], prefs: Preferences, retry_hint: str | None = None
    ) -> LLMResult[RecipesLLM]: ...

    @abstractmethod
    async def health(self) -> dict[str, Any]: ...

    async def aclose(self) -> None:  # pragma: no cover
        return None
