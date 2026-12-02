"""Ollama client for ``POST /api/chat`` with JSON Schema structured output."""

from __future__ import annotations

import base64
import time
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from app.config import Settings
from app.llm.base import LLMBadOutput, LLMClient, LLMResult, LLMUnavailable
from app.schemas import LLMMetrics, Preferences, RecipesLLM, VisionLLM
from app.services import prompts

M = TypeVar("M", bound=BaseModel)


class OllamaClient(LLMClient):
    mode = "ollama"

    def __init__(self, settings: Settings, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.s = settings
        self._http = httpx.AsyncClient(
            base_url=settings.ollama_url,
            timeout=httpx.Timeout(settings.request_timeout_s, connect=5.0),
            transport=transport,
        )

    async def aclose(self) -> None:
        await self._http.aclose()

    async def _chat(
        self,
        model: str,
        messages: list[dict[str, Any]],
        schema: type[M],
        num_predict: int | None = None,
        repeat_penalty: float | None = None,
    ) -> LLMResult[M]:
        options: dict[str, Any] = {"temperature": self.s.temperature}
        if num_predict:
            options["num_predict"] = num_predict
        if repeat_penalty:
            options["repeat_penalty"] = repeat_penalty
        payload = {
            "model": model,
            "messages": messages,
            "stream": False,
            "format": schema.model_json_schema(),
            "keep_alive": self.s.keep_alive,
            "options": options,
        }
        t0 = time.perf_counter()
        try:
            resp = await self._http.post("/api/chat", json=payload)
        except httpx.TimeoutException as e:
            raise LLMUnavailable(f"model did not answer within {self.s.request_timeout_s:.0f}s") from e
        except httpx.HTTPError as e:
            raise LLMUnavailable(f"No se pudo conectar con Ollama ({type(e).__name__})") from e

        if resp.status_code == 404:
            raise LLMUnavailable(f"model '{model}' is not pulled in Ollama")
        if resp.status_code >= 500:
            raise LLMUnavailable(f"Ollama returned {resp.status_code}: {resp.text[:200]}")
        if resp.status_code >= 400:
            raise LLMBadOutput(f"Ollama rejected the request ({resp.status_code}): {resp.text[:200]}")

        body = resp.json()
        content = (body.get("message") or {}).get("content", "")
        try:
            data = schema.model_validate_json(content)
        except ValidationError as e:
            raise LLMBadOutput(f"invalid model JSON: {e.errors()[:2]}") from e

        latency_ms = int((time.perf_counter() - t0) * 1000)
        eval_count = body.get("eval_count")
        eval_ns = body.get("eval_duration")
        tps = round(eval_count / eval_ns * 1e9, 1) if eval_count and eval_ns else None
        load_ns = body.get("load_duration")
        metrics = LLMMetrics(
            model=model,
            latency_ms=latency_ms,
            tokens_per_second=tps,
            prompt_tokens=body.get("prompt_eval_count"),
            completion_tokens=eval_count,
            load_ms=int(load_ns / 1e6) if load_ns else None,
        )
        return LLMResult(data=data, metrics=metrics)

    async def detect_ingredients(self, jpeg: bytes) -> LLMResult[VisionLLM]:
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": prompts.VISION_SYSTEM},
            {
                "role": "user",
                "content": prompts.VISION_USER,
                "images": [base64.b64encode(jpeg).decode("ascii")],
            },
        ]
        return await self._chat(
            self.s.vision_model,
            messages,
            VisionLLM,
            num_predict=1024,
            repeat_penalty=self.s.vision_repeat_penalty,
        )

    async def generate_recipes(
        self, ingredients: list[str], prefs: Preferences, retry_hint: str | None = None
    ) -> LLMResult[RecipesLLM]:
        messages = [
            {"role": "system", "content": prompts.RECIPES_SYSTEM},
            {"role": "user", "content": prompts.recipes_user_prompt(ingredients, prefs, retry_hint)},
        ]
        return await self._chat(self.s.text_model, messages, RecipesLLM, num_predict=2048)

    async def health(self) -> dict[str, Any]:
        try:
            resp = await self._http.get("/api/tags", timeout=self.s.health_timeout_s)
            resp.raise_for_status()
            names = {m.get("name") for m in resp.json().get("models", [])} | {
                m.get("model") for m in resp.json().get("models", [])
            }
        except (httpx.HTTPError, ValueError) as e:
            return {"status": "down", "error": type(e).__name__}

        def present(tag: str) -> bool:
            return tag in names or (":" not in tag and f"{tag}:latest" in names)

        vision_ok, text_ok = present(self.s.vision_model), present(self.s.text_model)
        return {
            "status": "up" if vision_ok and text_ok else "degraded",
            "models_present": {self.s.vision_model: vision_ok, self.s.text_model: text_ok},
        }
