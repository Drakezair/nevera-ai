"""Shared orchestration used by the API and the eval runner."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field

from app.llm import LLMBadOutput, LLMClient
from app.schemas import (
    Ingredient,
    LLMMetrics,
    Preferences,
    RecipeLLM,
    RecipesResponse,
)
from app.services.normalize import normalize_ingredients, normalize_names
from app.services.validation import validate_recipes

log = logging.getLogger("nevera.pipeline")


@dataclass
class AnalyzeOutcome:
    ingredients: list[Ingredient]
    raw: list[Ingredient]
    metrics: LLMMetrics


@dataclass
class RecipesOutcome:
    response: RecipesResponse
    raw: list[RecipeLLM] = field(default_factory=list)


async def analyze_image(llm: LLMClient, jpeg: bytes, max_attempts: int = 2) -> AnalyzeOutcome:
    last: LLMBadOutput | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            res = await llm.detect_ingredients(jpeg)
        except LLMBadOutput as e:
            log.warning("vision_bad_output", extra={"attempt": attempt, "error": str(e)})
            last = e
            continue
        raw = [Ingredient(name=i.name, quantity=i.quantity, confidence=i.confidence) for i in res.data.ingredients]
        res.metrics.attempts = attempt
        return AnalyzeOutcome(ingredients=normalize_ingredients(raw), raw=raw, metrics=res.metrics)
    assert last is not None
    raise last


async def make_recipes(
    llm: LLMClient, ingredients: list[str], prefs: Preferences, max_attempts: int = 2
) -> RecipesOutcome:
    """Generate recipes, validate them and retry once on invalid JSON or zero survivors."""
    user = normalize_names(ingredients) or ingredients
    hint: str | None = None
    last_error: LLMBadOutput | None = None
    best: RecipesOutcome | None = None
    total_ms = 0
    t0 = time.perf_counter()

    for attempt in range(1, max_attempts + 1):
        try:
            res = await llm.generate_recipes(user, prefs, retry_hint=hint)
        except LLMBadOutput as e:
            log.warning("recipes_bad_output", extra={"attempt": attempt, "error": str(e)})
            last_error = e
            hint = "Tu respuesta anterior no era JSON válido. Responde solo con el JSON del esquema."
            continue

        t_val = time.perf_counter()
        recipes, shopping, report = validate_recipes(res.data.recipes, user, prefs)
        validation_ms = int((time.perf_counter() - t_val) * 1000)
        total_ms = int((time.perf_counter() - t0) * 1000)
        res.metrics.attempts = attempt
        res.metrics.latency_ms = total_ms
        log.info(
            "recipes_validated",
            extra={
                "attempt": attempt,
                "generated": report.generated,
                "kept": report.kept,
                "missing_fixed": report.missing_fixed,
                "validation_ms": validation_ms,
            },
        )
        outcome = RecipesOutcome(
            response=RecipesResponse(recipes=recipes, shopping_list=shopping, validation=report, metrics=res.metrics),
            raw=res.data.recipes,
        )
        if recipes:
            return outcome
        best = outcome
        hint = (
            f"Ninguna receta cumplía: máximo {prefs.max_minutes} minutos y dieta {prefs.diet}. "
            "Respeta ambas condiciones estrictamente."
        )

    if best is not None:
        return best
    assert last_error is not None
    raise last_error
