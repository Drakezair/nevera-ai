"""LLM prompts. The product targets Spanish, so prompts are in Spanish."""

from __future__ import annotations

from app.schemas import Preferences

VISION_SYSTEM = (
    "Eres un asistente de cocina que identifica alimentos en fotos de neveras y despensas. "
    "Respondes SOLO con JSON válido según el esquema."
)

VISION_USER = """Mira la foto y lista SOLO los ingredientes o alimentos que se ven claramente.

Reglas:
- Nombre en español, en singular y en minúsculas (ej.: "huevo", "leche", "tomate", "queso").
- No inventes: si no estás seguro de que algo está en la foto, no lo pongas.
- Si lo ves pero dudas qué es exactamente, ponlo con confianza "baja".
- No incluyas la nevera, estantes, envases vacíos, bolsas ni objetos que no sean comida.
- "quantity" es opcional y aproximada (ej.: "6", "medio litro", "1 paquete").
- "confidence": "alta", "media" o "baja".
- Máximo 25 ingredientes."""

RECIPES_SYSTEM = (
    "Eres un chef práctico que propone recetas caseras realistas en español. "
    "Respondes SOLO con JSON válido según el esquema."
)

_DIET_TEXT = {
    "ninguna": "sin restricciones",
    "vegetariana": "vegetariana (sin carne, pollo, pescado ni mariscos)",
    "vegana": "vegana (sin ningún producto animal: ni carne, ni pescado, ni huevo, ni lácteos, ni miel)",
    "sin gluten": "sin gluten (sin trigo, pan, pasta normal, cebada ni centeno)",
    "sin lactosa": "sin lactosa (sin leche, queso, mantequilla, crema ni yogur de vaca)",
}


def recipes_user_prompt(ingredients: list[str], prefs: Preferences, retry_hint: str | None = None) -> str:
    lines = [
        "Ingredientes que tengo: " + ", ".join(ingredients) + ".",
        "",
        "Propón exactamente 3 recetas distintas que aprovechen al máximo esos ingredientes.",
        f"- Dieta: {_DIET_TEXT.get(prefs.diet, prefs.diet)}.",
        f"- Tiempo total máximo: {prefs.max_minutes} minutos ('minutes' debe ser <= {prefs.max_minutes}).",
        f"- Porciones: {prefs.servings}.",
        "- Asume que tengo sal, pimienta, aceite, agua y azúcar.",
        "- 'ingredients': todos los ingredientes de la receta con cantidad.",
        "- 'uses': cuáles de MIS ingredientes usa.",
        "- 'missing': ingredientes de la receta que NO están en mi lista (idealmente 0 a 3).",
        "- 'difficulty': 'fácil', 'media' o 'difícil'.",
        "- 'steps': entre 3 y 8 pasos claros y breves.",
        "- Todo en español.",
    ]
    if retry_hint:
        lines += ["", f"IMPORTANTE: {retry_hint}"]
    return "\n".join(lines)
