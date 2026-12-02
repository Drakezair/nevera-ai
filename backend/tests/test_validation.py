from app.schemas import Preferences, RecipeIngredientLLM, RecipeLLM
from app.services.validation import (
    build_shopping_list,
    diet_violation,
    missing_is_consistent,
    validate_recipes,
)


def recipe(
    title: str = "Receta",
    minutes: int = 20,
    ings: list[str] | None = None,
    missing: list[str] | None = None,
    uses: list[str] | None = None,
) -> RecipeLLM:
    ings = ings or ["huevo", "tomate", "cebolla"]
    return RecipeLLM(
        title=title,
        description="d",
        minutes=minutes,
        difficulty="fácil",
        servings=2,
        ingredients=[RecipeIngredientLLM(name=i, quantity="1") for i in ings],
        uses=uses or [],
        missing=missing or [],
        steps=["paso 1", "paso 2"],
    )


USER = ["huevos", "tomate", "queso"]


def test_removes_from_missing_what_user_has_and_recalculates_uses() -> None:
    r = recipe(ings=["huevo", "tomate", "cebolla", "sal"], missing=["huevo", "tomate"], uses=[])
    assert not missing_is_consistent(r, USER)
    kept, shopping, report = validate_recipes([r], USER, Preferences())
    out = kept[0]
    assert out.missing == ["cebolla"]
    assert set(out.uses) == {"huevo", "tomate"}
    assert out.have_count == 2 and out.total_count == 3  # 'sal' es básico y no cuenta
    assert report.missing_fixed == 1
    assert [s.name for s in shopping] == ["cebolla"]
    assert out.corrections  # deja constancia de lo corregido


def test_missing_item_not_listed_in_ingredients_is_added() -> None:
    r = recipe(ings=["huevo"], missing=["espinaca"])
    out = validate_recipes([r], USER, Preferences())[0][0]
    assert "espinaca" in out.missing
    assert any(i.name == "espinaca" and not i.have for i in out.ingredients)


def test_consistent_recipe_is_not_counted_as_fixed() -> None:
    r = recipe(ings=["huevo", "tomate", "cebolla"], missing=["cebolla"])
    assert missing_is_consistent(r, USER)
    assert validate_recipes([r], USER, Preferences())[2].missing_fixed == 0


def test_discards_recipes_over_max_minutes() -> None:
    kept, _, report = validate_recipes([recipe("Rápida", 15), recipe("Lenta", 90)], USER, Preferences(max_minutes=30))
    assert [r.title for r in kept] == ["Rápida"]
    assert report.discarded[0].title == "Lenta"
    assert "90" in report.discarded[0].reason


def test_discards_evident_diet_violations() -> None:
    meat = recipe("Con pollo", ings=["pechuga de pollo", "tomate"])
    veg = recipe("Veggie", ings=["tomate", "queso"])
    kept, _, report = validate_recipes([meat, veg], USER, Preferences(diet="vegetariana"))
    assert [r.title for r in kept] == ["Veggie"]
    assert "pechuga de pollo" in report.discarded[0].reason


def test_diet_rules() -> None:
    assert diet_violation(["queso", "tomate"], "vegana") == "queso"
    assert diet_violation(["leche de coco", "tomate"], "vegana") is None
    assert diet_violation(["harina de maíz"], "sin gluten") is None
    assert diet_violation(["pasta", "tomate"], "sin gluten") == "pasta"
    assert diet_violation(["leche sin lactosa"], "sin lactosa") is None
    assert diet_violation(["mantequilla"], "sin lactosa") == "mantequilla"
    assert diet_violation(["salsa de tomate"], "vegetariana") is None
    assert diet_violation(["pollo"], "ninguna") is None


def test_shopping_list_consolidates_across_recipes() -> None:
    a = recipe("A", ings=["huevo", "cebolla", "ajo"])
    b = recipe("B", ings=["tomate", "cebollas", "cilantro"])
    kept, shopping, _ = validate_recipes([a, b], USER, Preferences())
    assert build_shopping_list(kept) == shopping
    names = {s.name: s.recipes for s in shopping}
    assert names["cebolla"] == ["A", "B"]
    assert shopping[0].name == "cebolla"  # el más compartido primero


def test_limit_and_duplicates() -> None:
    rs = [recipe("Uno"), recipe("uno"), recipe("Dos"), recipe("Tres"), recipe("Cuatro")]
    kept, _, report = validate_recipes(rs, USER, Preferences())
    assert [r.title for r in kept] == ["Uno", "Dos", "Tres"]
    assert report.discarded[0].reason == "Receta duplicada"
