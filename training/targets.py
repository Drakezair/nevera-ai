"""Correct teacher answers with Open Images verified labels."""

from __future__ import annotations

from typing import Any

from app.services.normalize import matches


def hit(name: str, group: str) -> str | None:
    """Return the alternative in ``group`` that matches ``name``."""
    return next((alt for alt in group.split("|") if matches(name, alt)), None)


def build_target(
    teacher: list[dict[str, Any]],
    expected: list[str],
    ignore: list[str],
    vocabulary: list[str],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    covered: set[str] = set()
    target: list[dict[str, Any]] = []
    st = {
        "kept_verified": 0,
        "kept_unverifiable": 0,
        "removed_hallucination": 0,
        "added_missed": 0,
    }
    seen_names: set[str] = set()
    for ing in teacher:
        name = ing["name"]
        group = next((g for g in expected if g not in covered and hit(name, g)), None)
        if group is not None:
            covered.add(group)
            name = hit(name, group) or name
            item = {"name": name, "quantity": ing.get("quantity"), "confidence": "alta"}
            st["kept_verified"] += 1
        elif any(matches(name, g.split("|")[0]) for g in expected):
            continue
        elif any(matches(name, v) for v in ignore) or not any(
            matches(name, v) for v in vocabulary
        ):
            item = {
                "name": name,
                "quantity": ing.get("quantity"),
                "confidence": ing.get("confidence", "media"),
            }
            st["kept_unverifiable"] += 1
        else:
            st["removed_hallucination"] += 1
            continue
        if item["name"] not in seen_names:
            seen_names.add(item["name"])
            target.append(item)
    for group in expected:
        if group not in covered:
            name = group.split("|")[0]
            if name not in seen_names:
                target.append({"name": name, "quantity": None, "confidence": "alta"})
                seen_names.add(name)
                st["added_missed"] += 1
    # Drop null keys: fewer tokens to generate.
    return [{k: v for k, v in it.items() if v is not None} for it in target], st
