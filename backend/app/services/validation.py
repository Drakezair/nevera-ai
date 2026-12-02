"""Deterministic validation of LLM recipes.

Fixes missing/uses lists and discards recipes that break time or diet limits.
"""

from __future__ import annotations

from collections.abc import Iterable

from app.schemas import (
    DiscardedRecipe,
    Preferences,
    Recipe,
    RecipeIngredient,
    RecipeLLM,
    ShoppingItem,
    ValidationReport,
)
from app.services.normalize import clean_name, has_ingredient, key, matches, normalize_names

# Pantry staples never counted as missing.
PANTRY_STAPLES: tuple[str, ...] = ("sal", "pimienta", "aceite", "agua", "azúcar")

_MEAT = (
    "pollo",
    "pechuga",
    "muslo",
    "res",
    "carne",
    "cerdo",
    "tocino",
    "beicon",
    "bacon",
    "panceta",
    "jamón",
    "chorizo",
    "salchicha",
    "salchichón",
    "salami",
    "mortadela",
    "pavo",
    "cordero",
    "lomo",
    "costilla",
    "chuleta",
    "pescado",
    "atún",
    "salmón",
    "tilapia",
    "merluza",
    "sardina",
    "anchoa",
    "camarón",
    "gamba",
    "langostino",
    "marisco",
    "calamar",
    "pulpo",
    "mejillón",
    "almeja",
    "cangrejo",
    "gelatina",
    "caldo de pollo",
    "caldo de res",
    "carne molida",
)
_ANIMAL = (
    "huevo",
    "leche",
    "queso",
    "mantequilla",
    "crema de leche",
    "yogur",
    "miel",
    "requesón",
    "mayonesa",
    "suero",
    "ghee",
    "leche condensada",
    "helado",
)
_DAIRY = (
    "leche",
    "queso",
    "mantequilla",
    "crema de leche",
    "yogur",
    "requesón",
    "leche condensada",
    "helado",
    "ghee",
    "suero",
)
_GLUTEN = (
    "trigo",
    "harina",
    "pan",
    "pasta",
    "espagueti",
    "spaghetti",
    "fideo",
    "macarrón",
    "cebada",
    "centeno",
    "cuscús",
    "galleta",
    "cerveza",
    "seitán",
    "sémola",
    "tortilla de trigo",
    "pan rallado",
    "lasaña",
    "ravioli",
    "tallarín",
    "bizcocho",
)
# Qualifiers that make a forbidden ingredient acceptable (e.g. "leche de coco").
_PLANT_OK = ("vegana", "vegano", "vegetal", "almendra", "soya", "soja", "coco", "avena", "arroz", "sin lactosa")
_GLUTEN_OK = ("sin gluten", "maíz", "arroz", "almendra", "garbanzo", "yuca", "papa", "coco")

_DIET_RULES: dict[str, tuple[tuple[str, ...], tuple[str, ...]]] = {
    "vegetariana": (_MEAT, ()),
    "vegana": (_MEAT + _ANIMAL, _PLANT_OK),
    "sin lactosa": (_DAIRY, _PLANT_OK),
    "sin gluten": (_GLUTEN, _GLUTEN_OK),
}


def is_staple(name: str) -> bool:
    k = key(name)
    return k in {key(s) for s in PANTRY_STAPLES}


def diet_violation(ingredient_names: Iterable[str], diet: str) -> str | None:
    """Return the ingredient that clearly breaks the diet, or None."""
    if diet not in _DIET_RULES:
        return None
    forbidden, allowed_qualifiers = _DIET_RULES[diet]
    for raw in ingredient_names:
        k = key(raw)
        words = set(k.split())
        if any(key(q) in k for q in allowed_qualifiers):
            continue
        for bad in forbidden:
            kb = key(bad)
            if (" " in kb and kb in k) or kb in words:
                return clean_name(raw) or raw
    return None


def missing_is_consistent(recipe: RecipeLLM | Recipe, user: list[str]) -> bool:
    """True when ``missing`` lists nothing the user has and omits nothing they lack."""
    declared = [m for m in recipe.missing if not is_staple(m)]
    if any(has_ingredient(m, user) for m in declared):
        return False
    for ing in recipe.ingredients:
        if is_staple(ing.name) or has_ingredient(ing.name, user):
            continue
        if not any(matches(ing.name, m) for m in declared):
            return False
    return True


def respects_prefs(recipe: RecipeLLM | Recipe, prefs: Preferences) -> bool:
    names = [i.name for i in recipe.ingredients]
    return recipe.minutes <= prefs.max_minutes and diet_violation(names, prefs.diet) is None


def _fix_recipe(raw: RecipeLLM, user: list[str]) -> Recipe:
    corrections: list[str] = []
    ingredients: list[RecipeIngredient] = []
    seen: set[str] = set()

    pool = [(i.name, i.quantity) for i in raw.ingredients] + [(m, None) for m in raw.missing]
    for name, qty in pool:
        canon = clean_name(name)
        if not canon or key(canon) in seen:
            continue
        seen.add(key(canon))
        have = is_staple(canon) or has_ingredient(canon, user)
        ingredients.append(RecipeIngredient(name=canon, quantity=qty, have=have))

    # Recompute uses/missing from scratch.
    uses = [i.name for i in ingredients if i.have and not is_staple(i.name)]
    missing = [i.name for i in ingredients if not i.have]

    declared_missing = normalize_names(raw.missing)
    wrongly_missing = [m for m in declared_missing if has_ingredient(m, user) and not is_staple(m)]
    if wrongly_missing:
        corrections.append("Ya tienes: " + ", ".join(wrongly_missing))
    forgotten = [m for m in missing if not any(matches(m, d) for d in declared_missing)]
    if forgotten:
        corrections.append("Faltaba declarar: " + ", ".join(forgotten))

    countable = [i for i in ingredients if not is_staple(i.name)]
    return Recipe(
        title=raw.title.strip()[:120],
        description=raw.description.strip()[:400],
        minutes=max(1, raw.minutes),
        difficulty=raw.difficulty,
        servings=max(1, raw.servings),
        ingredients=ingredients,
        uses=uses,
        missing=missing,
        steps=[s.strip() for s in raw.steps if s and s.strip()][:15],
        have_count=sum(1 for i in countable if i.have),
        total_count=len(countable),
        corrections=corrections,
    )


def validate_recipes(
    raw_recipes: list[RecipeLLM], user_ingredients: list[str], prefs: Preferences, limit: int = 3
) -> tuple[list[Recipe], list[ShoppingItem], ValidationReport]:
    user = normalize_names(user_ingredients)
    kept: list[Recipe] = []
    discarded: list[DiscardedRecipe] = []
    missing_fixed = 0
    titles: set[str] = set()

    for raw in raw_recipes:
        title_key = key(raw.title)
        if title_key in titles:
            discarded.append(DiscardedRecipe(title=raw.title, reason="Receta duplicada"))
            continue
        titles.add(title_key)
        if raw.minutes > prefs.max_minutes:
            discarded.append(
                DiscardedRecipe(title=raw.title, reason=f"Tarda {raw.minutes} min (máximo {prefs.max_minutes})")
            )
            continue
        bad = diet_violation([i.name for i in raw.ingredients] + list(raw.missing), prefs.diet)
        if bad:
            discarded.append(DiscardedRecipe(title=raw.title, reason=f"Contiene {bad}: no es {prefs.diet}"))
            continue
        if not raw.ingredients or not raw.steps:
            discarded.append(DiscardedRecipe(title=raw.title, reason="Receta incompleta"))
            continue
        if not missing_is_consistent(raw, user):
            missing_fixed += 1
        kept.append(_fix_recipe(raw, user))
        if len(kept) >= limit:
            break

    report = ValidationReport(
        generated=len(raw_recipes), kept=len(kept), missing_fixed=missing_fixed, discarded=discarded
    )
    return kept, build_shopping_list(kept), report


def build_shopping_list(recipes: list[Recipe]) -> list[ShoppingItem]:
    items: dict[str, ShoppingItem] = {}
    for r in recipes:
        for m in r.missing:
            k = key(m)
            match = next((ik for ik in items if matches(ik, k)), None)
            if match is None:
                items[k] = ShoppingItem(name=m, recipes=[r.title])
            elif r.title not in items[match].recipes:
                items[match].recipes.append(r.title)
    return sorted(items.values(), key=lambda i: (-len(i.recipes), i.name))
