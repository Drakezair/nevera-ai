"""Build the before/after data for the fine-tuning page.

Compares the latest Open Images runs of the base and fine-tuned models photo by
photo, adds the training log and teacher stats from the Hub, and writes small
WebP copies of the photos whose result changed.

    python evals/compare.py
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
from app.services.evals_store import load_runs

DATASET = ROOT / "evals" / "dataset" / "openimages"
OUT_JSON = ROOT / "frontend" / "src" / "data" / "finetune-compare.json"
OUT_IMG = ROOT / "frontend" / "public" / "compare"
HUB = "https://huggingface.co"


def hub_file(repo: str, path: str, dataset: bool = False) -> str:
    kind = "datasets/" if dataset else ""
    with urllib.request.urlopen(
        f"{HUB}/{kind}{repo}/resolve/main/{path}", timeout=30
    ) as r:
        return r.read().decode("utf-8")


def latest(model: str) -> dict[str, Any]:
    runs = [
        r
        for r in load_runs(ROOT / "evals" / "results")
        if r["vision_model"] == model
        and r.get("dataset") == "openimages"
        and r.get("vision")
    ]
    if not runs:
        sys.exit(f"No Open Images run for {model}")
    return runs[-1]


def metrics(run: dict[str, Any]) -> dict[str, Any]:
    v = run["vision"]
    rows = v["per_image"]
    return {
        "model": run["vision_model"],
        "date": run["date"],
        "images": v["images"],
        "errors": v.get("errors", 0),
        "precision": v["precision"],
        "recall": v["recall"],
        "f1": v["f1"],
        "p50_ms": v["latency_ms"]["p50"],
        "p95_ms": v["latency_ms"]["p95"],
        "oov_per_image": v.get("oov_per_image"),
        "found": sum(
            len(r["expected"]) - len(r["false_negatives"]) for r in rows if "f1" in r
        ),
        "expected": sum(len(r["expected"]) for r in rows if "f1" in r),
        "false_positives": sum(len(r["false_positives"]) for r in rows if "f1" in r),
    }


def photo(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "predicted": row.get("predicted", []),
        "false_positives": row.get("false_positives", []),
        "false_negatives": row.get("false_negatives", []),
        "not_scored": row.get("not_scored", []),
        "f1": row.get("f1"),
    }


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--base", default="qwen3-vl:4b-instruct")
    ap.add_argument("--tuned", default="nevera-vision:4b")
    ap.add_argument("--user", default="luisandrademe")
    ap.add_argument("--width", type=int, default=560)
    args = ap.parse_args()

    base, tuned = latest(args.base), latest(args.tuned)
    attribution = {
        r["file"]: r
        for r in csv.DictReader((DATASET / "ATTRIBUTION.csv").open(encoding="utf-8"))
    }
    before = {r["image"]: r for r in base["vision"]["per_image"]}
    after = {r["image"]: r for r in tuned["vision"]["per_image"]}

    photos, tally = [], {"better": 0, "worse": 0, "same": 0}
    for name in sorted(before.keys() & after.keys()):
        b, a = before[name], after[name]
        fb, fa = b.get("f1") or 0.0, a.get("f1") or 0.0
        outcome = "better" if fa > fb + 1e-9 else "worse" if fa < fb - 1e-9 else "same"
        tally[outcome] += 1
        if outcome == "same":
            continue
        credit = attribution.get(name, {})
        photos.append(
            {
                "id": Path(name).stem,
                "outcome": outcome,
                "expected": a["expected"],
                "before": photo(b),
                "after": photo(a),
                "title": credit.get("title", ""),
                "author": credit.get("author", ""),
                "source_url": credit.get("source_url", ""),
                "license_url": credit.get("license", ""),
            }
        )
    photos.sort(
        key=lambda p: (
            p["outcome"] != "better",
            -abs((p["after"]["f1"] or 0) - (p["before"]["f1"] or 0)),
        )
    )

    OUT_IMG.mkdir(parents=True, exist_ok=True)
    keep = {f"{p['id']}.webp" for p in photos}
    for old in OUT_IMG.glob("*.webp"):
        if old.name not in keep:
            old.unlink()
    for p in photos:
        with Image.open(DATASET / f"{p['id']}.jpg") as im:
            im = im.convert("RGB")
            im.thumbnail((args.width, args.width))
            im.save(OUT_IMG / f"{p['id']}.webp", "WEBP", quality=78, method=6)
            p["w"], p["h"] = im.size

    adapter, dataset = (
        f"{args.user}/nevera-vision-4b-lora",
        f"{args.user}/nevera-ingredients",
    )
    log = [
        json.loads(line)
        for line in hub_file(adapter, "training/log.jsonl").splitlines()
    ]
    data = {
        "base": metrics(base),
        "tuned": metrics(tuned),
        "tally": tally,
        "photos": photos,
        "training": json.loads(hub_file(adapter, "training/summary.json")),
        "teacher": json.loads(hub_file(dataset, "sft_stats.json", dataset=True)),
        "loss": {
            "train": [[r["step"], r["train_loss"]] for r in log if "train_loss" in r],
            "val": [[r["step"], r["val_loss"]] for r in log if "val_loss" in r],
        },
        "links": {
            "dataset": f"{HUB}/datasets/{dataset}",
            "adapter": f"{HUB}/{adapter}",
            "gguf": f"{HUB}/{args.user}/nevera-vision-4b-GGUF",
            "notebook": "https://github.com/Drakezair/nevera-ai/blob/main/training/finetune.ipynb",
        },
    }
    OUT_JSON.write_text(
        json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    size = sum(f.stat().st_size for f in OUT_IMG.glob("*.webp"))
    print(
        f"✓ {len(photos)} changed photos ({tally}), {size / 1e6:.1f} MB of images → {OUT_JSON.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
