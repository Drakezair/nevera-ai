"""API contracts and structured-output schemas for the LLM.

``*LLM`` models are sent to Ollama as JSON Schema in the ``format`` field.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Confidence = Literal["alta", "media", "baja"]
Diet = Literal["ninguna", "vegetariana", "vegana", "sin gluten", "sin lactosa"]
Difficulty = Literal["fácil", "media", "difícil"]


# LLM structured output
class IngredientLLM(BaseModel):
    name: str = Field(description="Nombre en español, singular, minúsculas")
    quantity: str | None = Field(default=None, description="Cantidad aproximada, p. ej. '6', 'medio litro'")
    confidence: Confidence = "media"


class VisionLLM(BaseModel):
    ingredients: list[IngredientLLM]


class RecipeIngredientLLM(BaseModel):
    name: str
    quantity: str | None = None


class RecipeLLM(BaseModel):
    title: str
    description: str
    minutes: int
    difficulty: Difficulty
    servings: int
    ingredients: list[RecipeIngredientLLM]
    uses: list[str] = Field(description="Ingredientes del usuario que usa la receta")
    missing: list[str] = Field(description="Ingredientes que el usuario NO tiene")
    steps: list[str]


class RecipesLLM(BaseModel):
    recipes: list[RecipeLLM]


# Public API
class Ingredient(BaseModel):
    name: str
    quantity: str | None = None
    confidence: Confidence = "media"


class LLMMetrics(BaseModel):
    model: str
    latency_ms: int
    tokens_per_second: float | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    load_ms: int | None = None
    attempts: int = 1


class AnalyzeResponse(BaseModel):
    ingredients: list[Ingredient]
    model: str
    latency_ms: int
    metrics: LLMMetrics
    timings_ms: dict[str, int] = {}


class Preferences(BaseModel):
    diet: Diet = "ninguna"
    max_minutes: int = Field(default=45, ge=5, le=240)
    servings: int = Field(default=2, ge=1, le=12)


class RecipesRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    ingredients: list[str] = Field(min_length=1, max_length=40)
    prefs: Preferences = Preferences()

    @field_validator("ingredients")
    @classmethod
    def _clean(cls, v: list[str]) -> list[str]:
        cleaned = [i.strip()[:60] for i in v if i and i.strip()]
        if not cleaned:
            raise ValueError("ingredient list is empty")
        return cleaned


class RecipeIngredient(BaseModel):
    name: str
    quantity: str | None = None
    have: bool


class Recipe(BaseModel):
    title: str
    description: str
    minutes: int
    difficulty: Difficulty
    servings: int
    ingredients: list[RecipeIngredient]
    uses: list[str]
    missing: list[str]
    steps: list[str]
    have_count: int
    total_count: int
    corrections: list[str] = []


class ShoppingItem(BaseModel):
    name: str
    recipes: list[str]


class DiscardedRecipe(BaseModel):
    title: str
    reason: str


class ValidationReport(BaseModel):
    generated: int
    kept: int
    missing_fixed: int = Field(description="Recipes whose missing list had to be fixed")
    discarded: list[DiscardedRecipe] = []


class RecipesResponse(BaseModel):
    recipes: list[Recipe]
    shopping_list: list[ShoppingItem]
    validation: ValidationReport
    metrics: LLMMetrics


class DemoResponse(BaseModel):
    ingredients: list[Ingredient]
    prefs: Preferences
    recipes: RecipesResponse
