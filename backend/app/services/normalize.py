"""Deterministic normalization of Spanish ingredient names.

Lowercase, strip leading quantities, singularize head words, map regional aliases
and compare on an accent-free key.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from app.schemas import Confidence, Ingredient

_STOPWORDS = {"de", "del", "la", "el", "los", "las", "con", "en", "y", "al", "a"}
_PREPOSITIONS = {"de", "del", "con", "en", "al", "para"}

# Words ending in -s/-es that must not be singularized, plus irregular plurals.
_SINGULAR_EXCEPTIONS: dict[str, str] = {
    "chiles": "chile",
    "nueces": "nuez",
    "cuscús": "cuscús",
    "anís": "anís",
    "ananás": "ananás",
    "lunes": "lunes",
    "res": "res",
    "mies": "mies",
    "jamones": "jamón",
    "ajíes": "ají",
    "maníes": "maní",
    "tortillas": "tortilla",
    "pies": "pie",
    "brócolis": "brócoli",
    "gas": "gas",
    "tofus": "tofu",
    "gis": "gis",
    "mais": "maíz",
    "maiz": "maíz",
    "huevitos": "huevo",
}

# Regional aliases and synonyms -> canonical name (singular).
ALIASES: dict[str, str] = {
    "jitomate": "tomate",
    "palta": "aguacate",
    "patata": "papa",
    "frutilla": "fresa",
    "poroto": "frijol",
    "judía": "frijol",
    "fríjol": "frijol",
    "alubia": "frijol",
    "choclo": "maíz",
    "elote": "maíz",
    "zumo": "jugo",
    "melocotón": "durazno",
    "ejote": "judía verde",
    "habichuela": "judía verde",
    "betabel": "remolacha",
    "zapallo": "calabaza",
    "ahuyama": "calabaza",
    "auyama": "calabaza",
    "cambur": "plátano",
    "banana": "plátano",
    "banano": "plátano",
    "guineo": "plátano",
    "nata": "crema de leche",
    "crema": "crema de leche",
    "mantequilla de maní": "mantequilla de cacahuate",
    "pimentón rojo": "pimiento rojo",
    "pimentón": "pimiento",
    "morrón": "pimiento",
    "ají dulce": "pimiento",
    "huevo de gallina": "huevo",
    "huevo blanco": "huevo",
    "cebolla cabezona": "cebolla",
    "cebolla blanca": "cebolla",
    "ajo en diente": "ajo",
    "diente de ajo": "ajo",
    "cilantro fresco": "cilantro",
    "perejil fresco": "perejil",
    "agua mineral": "agua",
    "refresco de cola": "refresco",
    "gaseosa": "refresco",
    "seta": "champiñón",
    "hongo": "champiñón",
    "champiñon": "champiñón",
    "gamba": "camarón",
    "langostino": "camarón",
    "toronja": "pomelo",
    "col": "repollo",
    "ananá": "piña",
    "zucchini": "calabacín",
    "zapallito": "calabacín",
    "calabacita": "calabacín",
    "pimentón verde": "pimiento verde",
    "soda": "refresco",
}

# Things vision models report that are not food.
_GARBAGE = {
    "nevera",
    "refrigerador",
    "refrigeradora",
    "heladera",
    "frigorífico",
    "congelador",
    "estante",
    "repisa",
    "cajón",
    "puerta",
    "bandeja",
    "comida",
    "alimento",
    "alimentos",
    "producto",
    "bolsa",
    "recipiente",
    "envase",
    "botella",
    "frasco",
    "caja",
    "tupper",
    "táper",
    "plástico",
    "lata",
    "contenedor",
    "paquete",
    "objeto",
    "desconocido",
    "ninguno",
    "nada",
    "n/a",
    "na",
    "otro",
    "otros",
    "varios",
    "ingrediente",
    "vidrio",
    "imagen",
    "foto",
    "luz",
    "hielo",
    "etiqueta",
    "tapa",
    "plato",
    "vaso",
    "taza",
}

_LEADING_QTY = re.compile(r"^\s*(\d+([.,/]\d+)?|un|una|unos|unas|dos|tres|cuatro|cinco|media|medio)\s+", re.IGNORECASE)
_PARENS = re.compile(r"\(.*?\)")
_NON_WORD = re.compile(r"[^a-záéíóúüñ\s\-]")
_VOWELS = set("aeiouáéíóú")


def strip_accents(text: str) -> str:
    """Strip accents but keep ñ."""
    out: list[str] = []
    for ch in unicodedata.normalize("NFD", text):
        if unicodedata.category(ch) == "Mn":
            if ch == "̃" and out and out[-1] in "nN":
                out[-1] = "ñ" if out[-1] == "n" else "Ñ"
            continue
        out.append(ch)
    return "".join(out)


def singularize_word(word: str) -> str:
    if word in _SINGULAR_EXCEPTIONS:
        return _SINGULAR_EXCEPTIONS[word]
    if len(word) <= 3 or not word.endswith("s"):
        return word
    if word.endswith("ces"):
        return word[:-3] + "z"
    if word.endswith("ones"):
        return word[:-4] + "ón"
    if word.endswith("es") and len(word) > 4 and word[-3] in "lrndjy" and word[-4] in _VOWELS:
        # papeles→papel, panes→pan, yogures→yogur, frijoles→frijol
        return word[:-2]
    if word[-2] in _VOWELS:
        # huevos→huevo, tomates→tomate, papas→papa
        return word[:-1]
    return word


def singularize(phrase: str) -> str:
    words = phrase.split()
    out: list[str] = []
    seen_prep = False
    for w in words:
        if w in _PREPOSITIONS:
            seen_prep = True
        out.append(w if seen_prep else singularize_word(w))
    return " ".join(out)


def clean_name(raw: str) -> str:
    """Canonical display name (with accents), or '' for non-food."""
    if not raw:
        return ""
    name = raw.strip().lower()
    name = _PARENS.sub(" ", name)
    name = _LEADING_QTY.sub("", name)
    name = _NON_WORD.sub(" ", name)
    name = re.sub(r"\s+", " ", name).strip(" -")
    if not name or len(name) < 2 or len(name) > 40:
        return ""
    name = singularize(name)
    name = ALIASES.get(name, name)
    if name in _GARBAGE or strip_accents(name) in {strip_accents(g) for g in _GARBAGE}:
        return ""
    if not re.search(r"[a-záéíóúñ]{2,}", name):
        return ""
    return name


def key(name: str) -> str:
    """Comparison key: canonical and accent-free."""
    return strip_accents(clean_name(name) or name.strip().lower())


def tokens(name: str) -> frozenset[str]:
    return frozenset(t for t in key(name).split() if t not in _STOPWORDS)


def matches(a: str, b: str) -> bool:
    """Same ingredient: equal keys or word subset ('pollo' ~ 'pechuga de pollo', 'sal' !~ 'salsa')."""
    ka, kb = key(a), key(b)
    if not ka or not kb:
        return False
    if ka == kb:
        return True
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return False
    return ta <= tb or tb <= ta


def has_ingredient(name: str, pantry: Iterable[str]) -> bool:
    return any(matches(name, p) for p in pantry)


_CONF_RANK: dict[Confidence, int] = {"baja": 0, "media": 1, "alta": 2}


def normalize_ingredients(items: Iterable[Ingredient]) -> list[Ingredient]:
    """Clean, canonicalize and dedupe, keeping the highest confidence."""
    by_key: dict[str, Ingredient] = {}
    order: list[str] = []
    for it in items:
        name = clean_name(it.name)
        if not name:
            continue
        k = strip_accents(name)
        if k in by_key:
            prev = by_key[k]
            if _CONF_RANK[it.confidence] > _CONF_RANK[prev.confidence]:
                by_key[k] = prev.model_copy(update={"confidence": it.confidence})
            if not prev.quantity and it.quantity:
                by_key[k] = by_key[k].model_copy(update={"quantity": it.quantity})
            continue
        qty = (it.quantity or "").strip()[:30] or None
        by_key[k] = Ingredient(name=name, quantity=qty, confidence=it.confidence)
        order.append(k)
    return [by_key[k] for k in order]


def normalize_names(names: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for n in names:
        c = clean_name(n)
        if c and strip_accents(c) not in seen:
            seen.add(strip_accents(c))
            out.append(c)
    return out
