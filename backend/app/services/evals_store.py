import json
from pathlib import Path
from typing import Any


def dataset_of(run: dict[str, Any]) -> str:
    vision = run.get("vision") or {}
    return str(run.get("dataset") or Path(vision.get("dataset", "")).name or "")


def load_runs(directory: Path) -> list[dict[str, Any]]:
    """Latest run per (vision model, mode, dataset), oldest first."""
    latest: dict[tuple[str, str, str], dict[str, Any]] = {}
    for f in directory.glob("*.json") if directory.is_dir() else []:
        try:
            run = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        key = (run.get("vision_model", ""), run.get("mode", ""), dataset_of(run))
        if key not in latest or run.get("date", "") > latest[key].get("date", ""):
            latest[key] = run
    return sorted(latest.values(), key=lambda r: r.get("date", ""))
