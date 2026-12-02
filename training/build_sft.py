"""Build the SFT dataset with corrected self-distillation.

The base model labels each pool image through the production pipeline, then its
answer is corrected only where Open Images has verified labels:

    verified present           keep (confidence "alta")
    out of vocabulary          keep as is
    unverified class           keep as is
    verified absent            remove (hallucination)
    verified present, omitted  add

This fixes hallucinations and omissions without teaching the model to drop
ingredients outside the 34-class vocabulary.

    backend/.venv/bin/python training/build_sft.py --train 600 --val 100
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.config import Settings
from app.llm import LLMError, build_client
from app.services.images import prepare_image
from app.services.pipeline import analyze_image
from targets import build_target

POOL = ROOT / "training" / "data" / "pool"
OUT = ROOT / "training" / "data" / "sft"
TEACHER_DIR = ROOT / "training" / "data" / "teacher"


async def teacher_pass(
    files: list[str], model: str, max_side: int
) -> dict[str, list[dict[str, Any]]]:
    """Run the teacher through the production pipeline (cached, resumable)."""
    TEACHER_DIR.mkdir(parents=True, exist_ok=True)
    cache_path = TEACHER_DIR / f"{model.replace(':', '_').replace('/', '_')}.jsonl"
    cache: dict[str, list[dict[str, Any]]] = {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            cache[row["file"]] = row["ingredients"]
    s = Settings(
        llm_mode="ollama", vision_model=model, ollama_url="http://localhost:11434"
    )
    llm = build_client(s)
    todo = [f for f in files if f not in cache]
    print(
        f"→ teacher {model}: {len(cache)} cached, {len(todo)} to go",
        file=sys.stderr,
    )
    with cache_path.open("a", encoding="utf-8") as fh:
        for i, fname in enumerate(todo, 1):
            jpeg, _ = prepare_image((POOL / fname).read_bytes(), max_side)
            try:
                out = await analyze_image(llm, jpeg)
            except LLMError as e:
                print(f"  ✗ {fname}: {e}", file=sys.stderr)
                continue
            ings = [
                i.model_dump(include={"name", "quantity", "confidence"})
                for i in out.ingredients
            ]
            cache[fname] = ings
            fh.write(
                json.dumps({"file": fname, "ingredients": ings}, ensure_ascii=False)
                + "\n"
            )
            fh.flush()
            if i % 25 == 0:
                print(f"  {i}/{len(todo)}", file=sys.stderr)
    await llm.aclose()
    return cache


async def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--train", type=int, default=600)
    ap.add_argument("--val", type=int, default=100)
    ap.add_argument("--teacher", default="qwen3-vl:4b-instruct")
    ap.add_argument(
        "--max-side",
        type=int,
        default=768,
        help="Same as IMAGE_MAX_SIDE in production",
    )
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    labels: dict[str, Any] = json.loads(
        (POOL / "labels.json").read_text(encoding="utf-8")
    )
    vocabulary: list[str] = labels["_vocabulary"]
    files = sorted(k for k in labels if not k.startswith("_"))
    random.Random(args.seed).shuffle(files)
    splits = {
        "val": files[: args.val],
        "train": files[args.val : args.val + args.train],
    }

    teacher = await teacher_pass(
        splits["val"] + splits["train"], args.teacher, args.max_side
    )

    (OUT / "images").mkdir(parents=True, exist_ok=True)
    totals: dict[str, dict[str, int]] = {}
    for split, names in splits.items():
        agg = {
            "images": 0,
            "kept_verified": 0,
            "kept_unverifiable": 0,
            "removed_hallucination": 0,
            "added_missed": 0,
        }
        with (OUT / f"{split}.jsonl").open("w", encoding="utf-8") as fh:
            for fname in names:
                if fname not in teacher:
                    continue
                img = OUT / "images" / fname
                if not img.exists():
                    jpeg, _ = prepare_image((POOL / fname).read_bytes(), args.max_side)
                    img.write_bytes(jpeg)
                lab = labels[fname]
                target, st = build_target(
                    teacher[fname], lab["expected"], lab["ignore"], vocabulary
                )
                for k, v in st.items():
                    agg[k] += v
                agg["images"] += 1
                fh.write(
                    json.dumps(
                        {
                            "image": f"images/{fname}",
                            "target": {"ingredients": target},
                            "expected": lab["expected"],
                            "teacher": teacher[fname],
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
        totals[split] = agg
        print(f"✓ {split}: {agg}", file=sys.stderr)
    (OUT / "stats.json").write_text(
        json.dumps(
            {"teacher": args.teacher, "seed": args.seed, **totals},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    asyncio.run(main())
