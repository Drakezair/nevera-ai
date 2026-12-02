import pytest

from app.schemas import Ingredient
from app.services.normalize import clean_name, key, matches, normalize_ingredients, singularize


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Huevos", "huevo"),
        ("tomates", "tomate"),
        ("limones", "limón"),
        ("nueces", "nuez"),
        ("panes", "pan"),
        ("frijoles", "frijol"),
        ("chiles", "chile"),
        ("pechugas de pollo", "pechuga de pollo"),
        ("pimientos rojos", "pimiento rojo"),
        ("  6 HUEVOS  ", "huevo"),
        ("jitomates", "tomate"),
        ("palta", "aguacate"),
        ("leche (entera)", "leche"),
        ("arroz", "arroz"),
    ],
)
def test_clean_name(raw: str, expected: str) -> None:
    assert clean_name(raw) == expected


@pytest.mark.parametrize("garbage", ["", "  ", "estante", "Botella", "nevera", "123", "x", "a" * 60, "ninguno"])
def test_garbage_is_discarded(garbage: str) -> None:
    assert clean_name(garbage) == ""


def test_singularize_only_head_words() -> None:
    assert singularize("hojas de lechugas") == "hoja de lechugas"


def test_accent_insensitive_key() -> None:
    assert key("limón") == key("limon") == key("Limones")
    assert key("champiñones") == "champiñon"


def test_matches_subset_and_word_boundaries() -> None:
    assert matches("pollo", "pechuga de pollo")
    assert matches("aceite de oliva", "aceite")
    assert not matches("sal", "salsa")
    assert not matches("pan", "papa")


def test_normalize_dedups_and_keeps_highest_confidence() -> None:
    items = [
        Ingredient(name="Huevos", quantity=None, confidence="media"),
        Ingredient(name="huevo", quantity="6", confidence="alta"),
        Ingredient(name="estante", confidence="baja"),
        Ingredient(name="Limón", confidence="baja"),
        Ingredient(name="limones", confidence="media"),
    ]
    out = normalize_ingredients(items)
    assert [i.name for i in out] == ["huevo", "limón"]
    assert out[0].confidence == "alta" and out[0].quantity == "6"
    assert out[1].confidence == "media"
