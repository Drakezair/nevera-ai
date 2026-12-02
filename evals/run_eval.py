"""Evaluate ingredient detection and recipe quality using the backend code.

python evals/run_eval.py
python evals/run_eval.py --model qwen3-vl:2b-instruct
python evals/run_eval.py --mode mock
python evals/run_eval.py --dataset evals/dataset/openimages --skip-recipes
python evals/run_eval.py --table
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "backend"))

from app.config import Settings
from app.llm import LLMClient, LLMError, build_client
from app.schemas import Preferences
from app.services.images import prepare_image
from app.services.normalize import matches, normalize_names
from app.services.pipeline import analyze_image
from app.services.validation import (
    missing_is_consistent,
    respects_prefs,
    validate_recipes,
)

RESULTS = ROOT / "results"
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def _hit(pred: str, gold: str) -> bool:
    """``gold`` may list equivalent alternatives: "naranja|pomelo"."""
    return any(matches(pred, alt) for alt in gold.split("|"))


def match_sets(pred: list[str], gold: list[str]) -> tuple[int, list[str], list[str]]:
    """One-to-one matching on normalized names. Returns (tp, fp, fn)."""
    remaining = list(gold)
    fp: list[str] = []
    tp = 0
    for p in pred:
        hit = next((g for g in remaining if _hit(p, g)), None)
        if hit is None:
            fp.append(p)
        else:
            remaining.remove(hit)
            tp += 1
    return tp, fp, remaining


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return round(p, 3), round(r, 3), round(f, 3)


def percentile(values: list[float], q: float) -> float | None:
    if not values:
        return None
    s = sorted(values)
    k = (len(s) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (k - lo), 1)


def pct(n: int, d: int) -> float | None:
    return round(100 * n / d, 1) if d else None


async def eval_vision(llm: LLMClient, dataset: Path, max_side: int) -> dict[str, Any]:
    labels: dict[str, Any] = json.loads(
        (dataset / "labels.json").read_text(encoding="utf-8")
    )
    # Closed-vocabulary datasets: out-of-vocabulary predictions cannot be verified and are not scored.
    vocabulary: list[str] = labels.get("_vocabulary") or []
    rows: list[dict[str, Any]] = []
    oov_total = 0
    tp_all = fp_all = fn_all = 0
    latencies: list[float] = []
    tps: list[float] = []
    for fname, gold_raw in labels.items():
        path = dataset / fname
        if fname.startswith("_") or path.suffix.lower() not in IMAGE_EXT:
            continue
        ignore: list[str] = []
        if isinstance(gold_raw, dict):
            ignore = gold_raw.get("ignore", [])
            gold_raw = gold_raw.get("expected", [])
        if not isinstance(gold_raw, list):
            continue
        if not path.exists():
            print(f"  · {fname}: missing, skipped", file=sys.stderr)
            continue
        gold = ["|".join(normalize_names(g.split("|"))) for g in gold_raw]
        jpeg, _ = prepare_image(path.read_bytes(), max_side)
        t0 = time.perf_counter()
        try:
            out = await analyze_image(llm, jpeg)
        except LLMError as e:
            print(f"  ✗ {fname}: {e}", file=sys.stderr)
            rows.append({"image": fname, "error": str(e)})
            continue
        latency = (time.perf_counter() - t0) * 1000
        pred = [i.name for i in out.ingredients]
        scored, oov, ignored = pred, [], []
        if vocabulary:
            scored = []
            for name in pred:
                if any(_hit(name, g) for g in gold):
                    scored.append(name)
                elif any(matches(name, v) for v in ignore):
                    ignored.append(name)
                elif any(matches(name, v) for v in vocabulary):
                    scored.append(name)
                else:
                    oov.append(name)
            oov_total += len(oov)
        tp, fp, fn = match_sets(scored, gold)
        p, r, f = prf(tp, len(fp), len(fn))
        tp_all, fp_all, fn_all = tp_all + tp, fp_all + len(fp), fn_all + len(fn)
        latencies.append(latency)
        if out.metrics.tokens_per_second:
            tps.append(out.metrics.tokens_per_second)
        rows.append(
            {
                "image": fname,
                "precision": p,
                "recall": r,
                "f1": f,
                "latency_ms": round(latency),
                "predicted": pred,
                "expected": gold,
                "false_positives": fp,
                "false_negatives": fn,
                **({"not_scored": oov + ignored} if vocabulary else {}),
            }
        )
        print(
            f"  ✓ {fname}: P={p:.2f} R={r:.2f} F1={f:.2f} ({latency / 1000:.1f}s)",
            file=sys.stderr,
        )

    p, r, f = prf(tp_all, fp_all, fn_all)
    ok = [row for row in rows if "f1" in row]
    return {
        "dataset": str(dataset.relative_to(ROOT.parent))
        if dataset.is_relative_to(ROOT.parent)
        else str(dataset),
        "images": len(ok),
        "errors": len(rows) - len(ok),
        "precision": p,
        "recall": r,
        "f1": f,
        "macro_f1": round(statistics.mean(x["f1"] for x in ok), 3) if ok else None,
        "latency_ms": {
            "p50": percentile(latencies, 0.5),
            "p95": percentile(latencies, 0.95),
        },
        "tokens_per_second": round(statistics.mean(tps), 1) if tps else None,
        **(
            {
                "vocabulary_size": len(vocabulary),
                "oov_per_image": round(oov_total / len(ok), 2) if ok else None,
            }
            if vocabulary
            else {}
        ),
        "per_image": rows,
    }


async def eval_recipes(llm: LLMClient, cases_path: Path) -> dict[str, Any]:
    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    raw_total = raw_consistent = raw_prefs = 0
    val_total = val_consistent = val_prefs = 0
    latencies: list[float] = []
    tps: list[float] = []
    per_case = []
    for case in cases:
        prefs = Preferences(**case["prefs"])
        user = normalize_names(case["ingredients"])
        t0 = time.perf_counter()
        try:
            res = await llm.generate_recipes(user, prefs)
        except LLMError as e:
            print(f"  ✗ recipe {case['id']}: {e}", file=sys.stderr)
            per_case.append({"id": case["id"], "error": str(e)})
            continue
        latencies.append((time.perf_counter() - t0) * 1000)
        if res.metrics.tokens_per_second:
            tps.append(res.metrics.tokens_per_second)
        raw = res.data.recipes
        kept, _, report = validate_recipes(raw, user, prefs, limit=len(raw) or 3)
        rc = sum(missing_is_consistent(r, user) for r in raw)
        rp = sum(respects_prefs(r, prefs) for r in raw)
        vc = sum(missing_is_consistent(r, user) for r in kept)
        vp = sum(respects_prefs(r, prefs) for r in kept)
        raw_total += len(raw)
        raw_consistent += rc
        raw_prefs += rp
        val_total += len(kept)
        val_consistent += vc
        val_prefs += vp
        per_case.append(
            {
                "id": case["id"],
                "generated": len(raw),
                "kept": len(kept),
                "raw_missing_consistent": rc,
                "raw_respects_prefs": rp,
                "discarded": [d.model_dump() for d in report.discarded],
            }
        )
        print(
            f"  ✓ recipe {case['id']}: {rc}/{len(raw)} consistent before, {vc}/{len(kept)} after",
            file=sys.stderr,
        )
    return {
        "cases": len(cases),
        "recipes_generated": raw_total,
        "recipes_kept": val_total,
        "missing_consistent_pct": {
            "before": pct(raw_consistent, raw_total),
            "after": pct(val_consistent, val_total),
        },
        "respects_prefs_pct": {
            "before": pct(raw_prefs, raw_total),
            "after": pct(val_prefs, val_total),
        },
        "latency_ms": {
            "p50": percentile(latencies, 0.5),
            "p95": percentile(latencies, 0.95),
        },
        "tokens_per_second": round(statistics.mean(tps), 1) if tps else None,
        "per_case": per_case,
    }


def load_runs() -> list[dict[str, Any]]:
    runs = []
    for f in sorted(RESULTS.glob("*.json")):
        try:
            runs.append(json.loads(f.read_text(encoding="utf-8")))
        except json.JSONDecodeError:
            continue
    return runs


def fmt(v: Any, suffix: str = "") -> str:
    return "—" if v is None else f"{v}{suffix}"


def markdown_table(runs: list[dict[str, Any]]) -> str:
    latest: dict[tuple[str, str, str], dict[str, Any]] = {}
    for r in runs:
        latest[
            (r["vision_model"], r["mode"], (r.get("vision") or {}).get("dataset", ""))
        ] = r
    lines = [
        "| Vision model | Mode | Dataset | Images | Precision | Recall | F1 | p50 | p95 | tok/s |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in latest.values():
        v = r.get("vision") or {}
        lat = v.get("latency_ms") or {}
        p50 = round(lat["p50"] / 1000, 1) if lat.get("p50") else None
        p95 = round(lat["p95"] / 1000, 1) if lat.get("p95") else None
        lines.append(
            f"| `{r['vision_model']}` | {r['mode']} | {Path(v.get('dataset', '—')).name} | {fmt(v.get('images'))} | "
            f"{fmt(v.get('precision'))} | {fmt(v.get('recall'))} | {fmt(v.get('f1'))} | {fmt(p50, ' s')} | "
            f"{fmt(p95, ' s')} | {fmt(v.get('tokens_per_second'))} |"
        )
    rec_lines = [
        "",
        "| Text model | Mode | Recipes | `missing` consistent (before → after) | Respects time/diet (before → after) |",
        "|---|---|---:|---|---|",
    ]
    seen: dict[tuple[str, str], dict[str, Any]] = {}
    for r in runs:
        if r.get("recipes"):
            seen[(r["text_model"], r["mode"])] = r
    for r in seen.values():
        rc = r["recipes"]
        mc, rp = rc["missing_consistent_pct"], rc["respects_prefs_pct"]
        rec_lines.append(
            f"| `{r['text_model']}` | {r['mode']} | {rc['recipes_generated']} | "
            f"{fmt(mc['before'], '%')} → **{fmt(mc['after'], '%')}** | {fmt(rp['before'], '%')} → **{fmt(rp['after'], '%')}** |"
        )
    return "\n".join(lines + rec_lines)


def default_dataset() -> Path:
    photos = ROOT / "dataset" / "photos"
    labels = photos / "labels.json"
    if labels.exists():
        data = json.loads(labels.read_text(encoding="utf-8"))
        if any((photos / k).exists() for k in data if not k.startswith("_")):
            return photos
    return ROOT / "dataset" / "synthetic"


async def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--model", help="Vision model (default: VISION_MODEL)")
    ap.add_argument("--text-model", help="Text model (default: TEXT_MODEL)")
    ap.add_argument("--mode", choices=["ollama", "mock"], help="Default: LLM_MODE")
    ap.add_argument(
        "--ollama-url", help="Default: OLLAMA_URL or http://localhost:11434"
    )
    ap.add_argument("--dataset", type=Path, help="Folder with labels.json and images")
    ap.add_argument(
        "--cases", type=Path, default=ROOT / "dataset" / "recipe_cases.json"
    )
    ap.add_argument("--skip-vision", action="store_true")
    ap.add_argument("--skip-recipes", action="store_true")
    ap.add_argument(
        "--table", action="store_true", help="Print the table of saved results"
    )
    args = ap.parse_args()

    if args.table:
        print(markdown_table(load_runs()))
        return

    overrides: dict[str, Any] = {"mock_latency_ms": 0}
    if args.mode:
        overrides["llm_mode"] = args.mode
    if args.model:
        overrides["vision_model"] = args.model
    if args.text_model:
        overrides["text_model"] = args.text_model
    if args.ollama_url:
        overrides["ollama_url"] = args.ollama_url
    s = Settings(**overrides)
    if not args.ollama_url and "host.docker.internal" in s.ollama_url:
        s.ollama_url = "http://localhost:11434"  # fuera de Docker
    llm = build_client(s)
    dataset = (args.dataset or default_dataset()).resolve()

    print(
        f"→ mode={s.llm_mode} vision={s.vision_model} text={s.text_model} dataset={dataset}",
        file=sys.stderr,
    )
    if s.llm_mode == "ollama":
        h = await llm.health()
        if h["status"] == "down":
            sys.exit(f"✗ Ollama not reachable at {s.ollama_url} (make doctor)")

    started = datetime.now(UTC)
    result: dict[str, Any] = {
        "date": started.isoformat(timespec="seconds"),
        "mode": s.llm_mode,
        "vision_model": s.vision_model,
        "text_model": s.text_model,
        "image_max_side": s.image_max_side,
        "synthetic": dataset.name == "synthetic",
        "dataset": dataset.name,
    }
    if not args.skip_vision:
        print("→ Vision", file=sys.stderr)
        result["vision"] = await eval_vision(llm, dataset, s.image_max_side)
    if not args.skip_recipes:
        print("→ Recipes", file=sys.stderr)
        result["recipes"] = await eval_recipes(llm, args.cases)
    await llm.aclose()

    RESULTS.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-zA-Z0-9.-]+", "_", s.vision_model)
    if s.llm_mode == "mock":
        slug = f"mock_{slug}"
    out = RESULTS / f"{slug}-{started.strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"✓ Saved {out.relative_to(ROOT.parent)}\n", file=sys.stderr)
    print(markdown_table(load_runs()))


if __name__ == "__main__":
    asyncio.run(main())
