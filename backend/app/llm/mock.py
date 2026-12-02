"""Fake LLM client (``LLM_MODE=mock``) for UI work, tests and CI.

It reproduces common small-model mistakes so normalization and validation have work to do.
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from typing import Any

from app.config import Settings
from app.llm.base import LLMClient, LLMResult
from app.schemas import (
    IngredientLLM,
    LLMMetrics,
    Preferences,
    RecipeIngredientLLM,
    RecipeLLM,
    RecipesLLM,
    VisionLLM,
)
from app.services.normalize import has_ingredient

_VISION_PRESETS: list[list[tuple[str, str | None, str]]] = [
    [
        ("Huevos", "6", "alta"),
        ("leche", "1 litro", "alta"),
        ("tomates", "4", "alta"),
        ("queso", "1 bloque", "media"),
        ("cebolla", "2", "alta"),
        ("espinacas", "1 bolsa", "media"),
        ("limón", "3", "alta"),
        ("huevo", None, "media"),
        ("yogur", "2", "media"),
        ("pimiento rojo", "1", "baja"),
        ("estante", None, "baja"),
        ("zanahorias", "5", "alta"),
    ],
    [
        ("pechuga de pollo", "500 g", "alta"),
        ("papas", "6", "alta"),
        ("ajo", "1 cabeza", "media"),
        ("limones", "2", "alta"),
        ("mantequilla", None, "media"),
        ("arroz", "1 bolsa", "alta"),
        ("cilantro", None, "baja"),
        ("cebollas", "3", "alta"),
        ("Botella", None, "baja"),
        ("champiñones", "1 bandeja", "media"),
    ],
    [
        ("aguacate", "2", "alta"),
        ("tortillas de maíz", "1 paquete", "alta"),
        ("frijoles", "1 lata", "media"),
        ("jitomates", "3", "alta"),
        ("queso fresco", None, "media"),
        ("chiles", "4", "baja"),
        ("cebolla morada", "1", "alta"),
        ("huevos", "12", "alta"),
        ("leche", None, "media"),
    ],
]

# (title, description, minutes, difficulty, [(ingredient, quantity)], steps, compatible diets)
_T = tuple[str, str, int, str, list[tuple[str, str]], list[str], set[str]]
_ALL = {"ninguna", "vegetariana", "vegana", "sin gluten", "sin lactosa"}
_TEMPLATES: list[_T] = [
    (
        "Tortilla española de papa y cebolla",
        "Clásica, jugosa por dentro y dorada por fuera. Rinde para varios días.",
        35,
        "media",
        [("huevo", "5"), ("papa", "4 medianas"), ("cebolla", "1"), ("aceite", "1/2 taza"), ("sal", "al gusto")],
        [
            "Pela y corta las papas en láminas finas y la cebolla en juliana.",
            "Fríe papas y cebolla a fuego medio en abundante aceite hasta que estén tiernas, unos 15 minutos.",
            "Bate los huevos con sal, escurre las papas y mézclalas con el huevo.",
            "Cuaja la mezcla en una sartén caliente 4 minutos por lado, volteando con un plato.",
        ],
        {"ninguna", "vegetariana", "sin gluten", "sin lactosa"},
    ),
    (
        "Shakshuka de tomate y pimiento",
        "Huevos pochados en una salsa especiada de tomate. Un plato, cero complicaciones.",
        30,
        "fácil",
        [
            ("huevo", "4"),
            ("tomate", "4"),
            ("pimiento rojo", "1"),
            ("cebolla", "1"),
            ("ajo", "2 dientes"),
            ("comino", "1 cdta"),
            ("pan", "para acompañar"),
        ],
        [
            "Sofríe cebolla, pimiento y ajo picados durante 6 minutos.",
            "Agrega el tomate picado y el comino; cocina 10 minutos hasta espesar.",
            "Haz huecos en la salsa, casca los huevos y tapa hasta que la clara cuaje.",
            "Sirve con pan tostado.",
        ],
        {"ninguna", "vegetariana", "sin lactosa"},
    ),
    (
        "Arroz salteado con verduras y huevo",
        "El mejor destino para el arroz del día anterior. Listo en 20 minutos.",
        20,
        "fácil",
        [
            ("arroz", "2 tazas cocido"),
            ("huevo", "2"),
            ("zanahoria", "1"),
            ("cebolla", "1/2"),
            ("pimiento rojo", "1/2"),
            ("salsa de soya", "2 cdas"),
        ],
        [
            "Pica las verduras en cubos pequeños.",
            "Saltea las verduras a fuego alto 4 minutos.",
            "Empuja todo a un lado, revuelve los huevos y mezcla.",
            "Agrega el arroz y la salsa de soya; saltea 3 minutos más.",
        ],
        {"ninguna", "vegetariana", "sin lactosa"},
    ),
    (
        "Pasta cremosa de tomate y espinaca",
        "Salsa sedosa en el tiempo que tarda la pasta en cocerse.",
        25,
        "fácil",
        [
            ("pasta", "250 g"),
            ("tomate", "3"),
            ("espinaca", "2 tazas"),
            ("ajo", "2 dientes"),
            ("crema de leche", "1/2 taza"),
            ("queso", "rallado, al gusto"),
        ],
        [
            "Cuece la pasta en agua con sal.",
            "Sofríe el ajo, agrega el tomate picado y cocina 8 minutos.",
            "Añade la crema y la espinaca hasta que se marchite.",
            "Mezcla con la pasta y termina con queso.",
        ],
        {"ninguna", "vegetariana"},
    ),
    (
        "Pollo al limón con papas al horno",
        "Bandeja única: el pollo se dora mientras las papas absorben el jugo.",
        60,
        "media",
        [
            ("pechuga de pollo", "500 g"),
            ("papa", "4"),
            ("limón", "2"),
            ("ajo", "4 dientes"),
            ("romero", "2 ramitas"),
            ("aceite", "3 cdas"),
        ],
        [
            "Precalienta el horno a 200 °C.",
            "Corta las papas en gajos y colócalas con el pollo en una bandeja.",
            "Riega con jugo de limón, ajo machacado, romero, aceite y sal.",
            "Hornea 45 minutos, volteando a la mitad.",
        ],
        {"ninguna", "sin gluten", "sin lactosa"},
    ),
    (
        "Tacos de frijol con aguacate",
        "Frescos, rápidos y llenadores. Perfectos para una cena entre semana.",
        20,
        "fácil",
        [
            ("tortilla de maíz", "8"),
            ("frijol", "1 lata"),
            ("aguacate", "1"),
            ("tomate", "2"),
            ("cebolla morada", "1/2"),
            ("limón", "1"),
            ("cilantro", "un puñado"),
        ],
        [
            "Calienta los frijoles y machácalos ligeramente con sal.",
            "Pica tomate, cebolla y cilantro; mezcla con jugo de limón.",
            "Calienta las tortillas en un comal.",
            "Arma los tacos con frijol, aguacate en láminas y la salsa fresca.",
        ],
        _ALL,
    ),
    (
        "Ensalada tibia de garbanzos y verduras",
        "Proteína vegetal y mucho color. Sin horno y sin complicaciones.",
        15,
        "fácil",
        [
            ("garbanzo", "1 lata"),
            ("tomate", "2"),
            ("pepino", "1"),
            ("cebolla morada", "1/2"),
            ("limón", "1"),
            ("espinaca", "1 taza"),
        ],
        [
            "Escurre y saltea los garbanzos 3 minutos con sal y pimienta.",
            "Corta tomate, pepino y cebolla.",
            "Mezcla todo con la espinaca y aliña con limón y aceite.",
        ],
        _ALL,
    ),
    (
        "Crema de zanahoria y calabaza",
        "Suave, reconfortante y con un toque de jengibre.",
        40,
        "fácil",
        [
            ("zanahoria", "4"),
            ("calabaza", "300 g"),
            ("cebolla", "1"),
            ("jengibre", "1 trozo"),
            ("leche de coco", "1/2 taza"),
        ],
        [
            "Sofríe la cebolla y el jengibre.",
            "Agrega zanahoria y calabaza en trozos, cubre con agua y cocina 25 minutos.",
            "Licúa con la leche de coco y ajusta la sal.",
        ],
        _ALL,
    ),
    (
        "Huevos revueltos con tomate y queso",
        "Desayuno de diez minutos que nunca falla.",
        10,
        "fácil",
        [("huevo", "3"), ("tomate", "1"), ("queso", "50 g"), ("cebolla", "1/4"), ("mantequilla", "1 cda")],
        [
            "Pica tomate y cebolla y sofríelos en mantequilla.",
            "Agrega los huevos batidos y revuelve a fuego bajo.",
            "Apaga el fuego, añade el queso y sirve.",
        ],
        {"ninguna", "vegetariana", "sin gluten"},
    ),
    (
        "Bowl de yogur, avena y fruta",
        "Sin cocinar, para un desayuno o merienda en cinco minutos.",
        5,
        "fácil",
        [("yogur", "1 taza"), ("avena", "1/2 taza"), ("plátano", "1"), ("miel", "1 cda"), ("limón", "ralladura")],
        [
            "Sirve el yogur en un bol.",
            "Agrega avena, plátano en rodajas y ralladura de limón.",
            "Termina con un hilo de miel.",
        ],
        {"ninguna", "vegetariana"},
    ),
]


class MockClient(LLMClient):
    mode = "mock"

    def __init__(self, settings: Settings) -> None:
        self.s = settings

    async def _sleep(self, factor: float = 1.0) -> int:
        t0 = time.perf_counter()
        if self.s.mock_latency_ms > 0:
            await asyncio.sleep(self.s.mock_latency_ms * factor / 1000)
        return int((time.perf_counter() - t0) * 1000)

    async def detect_ingredients(self, jpeg: bytes) -> LLMResult[VisionLLM]:
        latency = await self._sleep(1.0)
        idx = int(hashlib.sha256(jpeg).hexdigest(), 16) % len(_VISION_PRESETS)
        items = [IngredientLLM(name=n, quantity=q, confidence=c) for n, q, c in _VISION_PRESETS[idx]]
        metrics = LLMMetrics(
            model=f"mock/{self.s.vision_model}",
            latency_ms=latency,
            tokens_per_second=38.5,
            prompt_tokens=612,
            completion_tokens=180,
        )
        return LLMResult(data=VisionLLM(ingredients=items), metrics=metrics)

    async def generate_recipes(
        self, ingredients: list[str], prefs: Preferences, retry_hint: str | None = None
    ) -> LLMResult[RecipesLLM]:
        latency = await self._sleep(1.6)

        def score(t: _T) -> tuple[int, int]:
            have = sum(1 for name, _ in t[4] if has_ingredient(name, ingredients))
            return (have, -t[2])

        compatible = [t for t in _TEMPLATES if prefs.diet in t[6] and t[2] <= prefs.max_minutes]
        chosen = sorted(compatible, key=score, reverse=True)[:3]
        # Like a small model, sometimes ignore the time limit.
        too_long = next((t for t in _TEMPLATES if t[2] > prefs.max_minutes and t not in chosen), None)
        if too_long:
            chosen.insert(1, too_long)

        recipes: list[RecipeLLM] = []
        for i, (title, desc, minutes, diff, ings, steps, _) in enumerate(chosen):
            uses = [n for n, _ in ings if has_ingredient(n, ingredients)]
            missing = [n for n, _ in ings if not has_ingredient(n, ingredients) and n not in ("sal", "aceite")]
            if i == 0 and uses and missing:
                # Typical mistake: mark an owned item as missing and forget a real one.
                missing = [uses[0], *missing[1:]]
            recipes.append(
                RecipeLLM(
                    title=title,
                    description=desc,
                    minutes=minutes,
                    difficulty=diff,
                    servings=prefs.servings,
                    ingredients=[RecipeIngredientLLM(name=n, quantity=q) for n, q in ings],
                    uses=uses,
                    missing=missing,
                    steps=steps,
                )
            )
        metrics = LLMMetrics(
            model=f"mock/{self.s.text_model}",
            latency_ms=latency,
            tokens_per_second=41.2,
            prompt_tokens=420,
            completion_tokens=890,
        )
        return LLMResult(data=RecipesLLM(recipes=recipes), metrics=metrics)

    async def health(self) -> dict[str, Any]:
        return {
            "status": "up",
            "models_present": {self.s.vision_model: True, self.s.text_model: True},
            "note": "LLM_MODE=mock: respuestas simuladas",
        }
