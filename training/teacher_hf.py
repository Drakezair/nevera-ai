"""Teacher pass on a GPU with transformers, resumable through the Hub.

Labels the training pool with the base model using the production prompt, image size
and post-processing, corrects the answers with the verified labels and pushes the
`sft` config.

    python training/teacher_hf.py --dataset luisandrademe/nevera-ingredients
"""

from __future__ import annotations

import argparse
import io
import json
import random
import re
import sys
import time
from pathlib import Path
from typing import Any

import torch
from datasets import Dataset, Image, load_dataset
from huggingface_hub import HfApi, hf_hub_download
from huggingface_hub.errors import EntryNotFoundError
from PIL import Image as PILImage
from pydantic import ValidationError
from transformers import AutoProcessor, Qwen3VLForConditionalGeneration

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "training")]
from app.schemas import Ingredient, VisionLLM
from app.services.images import prepare_image
from app.services.normalize import normalize_ingredients
from app.services.prompts import VISION_SYSTEM, VISION_USER
from publish_hf import ATTRIBUTION_FIELDS, render_dataset_card
from targets import build_target

FENCE = re.compile(r"^```(?:json)?\s*|\s*```$")
# Without Ollama's grammar the model sometimes translates the schema keys.
SPANISH_KEYS = {
    "ingredientes": "ingredients",
    "nombre": "name",
    "cantidad": "quantity",
    "confianza": "confidence",
}


def english_keys(value: Any) -> Any:
    if isinstance(value, dict):
        return {SPANISH_KEYS.get(k, k): english_keys(v) for k, v in value.items()}
    if isinstance(value, list):
        return [english_keys(v) for v in value]
    return value


def parse(text: str) -> list[dict[str, Any]]:
    data = VisionLLM.model_validate(
        english_keys(json.loads(FENCE.sub("", text.strip())))
    )
    raw = [
        Ingredient(name=i.name, quantity=i.quantity, confidence=i.confidence)
        for i in data.ingredients
    ]
    return [
        i.model_dump(include={"name", "quantity", "confidence"})
        for i in normalize_ingredients(raw)
    ]


def load_cache(
    api: HfApi, repo: str, path: str, local: Path
) -> dict[str, dict[str, Any]]:
    if not local.exists():
        try:
            local.write_bytes(
                Path(hf_hub_download(repo, path, repo_type="dataset")).read_bytes()
            )
        except EntryNotFoundError:
            return {}
    cache = {}
    for row in map(json.loads, local.read_text(encoding="utf-8").splitlines()):
        if "error" in row:
            try:
                row = {"file": row["file"], "ingredients": parse(row["raw"])}
            except (ValueError, ValidationError):
                pass
        cache[row["file"]] = row
    return cache


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--model", default="Qwen/Qwen3-VL-4B-Instruct")
    ap.add_argument("--train", type=int, default=600)
    ap.add_argument("--val", type=int, default=100)
    ap.add_argument("--batch", type=int, default=4)
    ap.add_argument(
        "--max-side", type=int, default=768, help="Same as IMAGE_MAX_SIDE in production"
    )
    ap.add_argument(
        "--repeat-penalty",
        type=float,
        default=1.1,
        help="Same as the production vision call",
    )
    ap.add_argument(
        "--save-every", type=int, default=50, help="Images between cache uploads"
    )
    ap.add_argument(
        "--limit", type=int, default=0, help="Label only N images and stop (smoke test)"
    )
    ap.add_argument("--work", type=Path, default=Path("/content/teacher"))
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    api = HfApi()
    repo = args.dataset
    args.work.mkdir(parents=True, exist_ok=True)
    cache_path = f"teacher/{args.model.split('/')[-1].lower()}.jsonl"
    local = args.work / "teacher.jsonl"
    cache = load_cache(api, repo, cache_path, local)

    pool = load_dataset(repo, "pool", split="train")
    vocabulary = json.loads(
        Path(hf_hub_download(repo, "vocabulary.json", repo_type="dataset")).read_text()
    )
    index = {f: i for i, f in enumerate(pool["file"])}
    files = sorted(index)
    random.Random(args.seed).shuffle(files)
    splits = {
        "validation": files[: args.val],
        "train": files[args.val : args.val + args.train],
    }
    todo = [f for f in splits["validation"] + splits["train"] if f not in cache]
    if args.limit:
        todo = todo[: args.limit]
    print(f"→ {len(cache)} cached, {len(todo)} to label", file=sys.stderr)

    jpegs: dict[str, bytes] = {}

    def jpeg(file: str) -> bytes:
        if file not in jpegs:
            buf = io.BytesIO()
            pool[index[file]]["image"].convert("RGB").save(buf, "JPEG", quality=95)
            jpegs[file] = prepare_image(buf.getvalue(), args.max_side)[0]
        return jpegs[file]

    if todo:
        # T4 reports bf16 support but only emulates it, which is several times slower.
        dtype = (
            torch.bfloat16
            if torch.cuda.get_device_capability()[0] >= 8
            else torch.float16
        )
        processor = AutoProcessor.from_pretrained(args.model)
        processor.tokenizer.padding_side = "left"
        model = (
            Qwen3VLForConditionalGeneration.from_pretrained(args.model, dtype=dtype)
            .to("cuda")
            .eval()
        )
        messages = [
            {"role": "system", "content": [{"type": "text", "text": VISION_SYSTEM}]},
            {
                "role": "user",
                "content": [{"type": "image"}, {"type": "text", "text": VISION_USER}],
            },
        ]
        prompt = processor.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        )
        t0, done = time.time(), 0
        with local.open("a", encoding="utf-8") as fh:
            for start in range(0, len(todo), args.batch):
                batch = todo[start : start + args.batch]
                images = [PILImage.open(io.BytesIO(jpeg(f))) for f in batch]
                enc = processor(
                    text=[prompt] * len(batch),
                    images=images,
                    padding=True,
                    return_tensors="pt",
                ).to("cuda")
                with torch.no_grad():
                    out = model.generate(
                        **enc,
                        max_new_tokens=1024,
                        do_sample=False,
                        repetition_penalty=args.repeat_penalty,
                    )
                texts = processor.batch_decode(
                    out[:, enc["input_ids"].shape[1] :], skip_special_tokens=True
                )
                for file, text in zip(batch, texts, strict=True):
                    try:
                        row = {"file": file, "ingredients": parse(text)}
                    except (ValueError, ValidationError) as e:
                        row = {
                            "file": file,
                            "error": str(e).splitlines()[0],
                            "raw": text[:2000],
                        }
                    cache[file] = row
                    fh.write(json.dumps(row, ensure_ascii=False) + "\n")
                fh.flush()
                done += len(batch)
                rate = (time.time() - t0) / done
                print(
                    f"  {done}/{len(todo)} · {rate:.1f} s/img · ETA {rate * (len(todo) - done) / 60:.0f} min",
                    file=sys.stderr,
                )
                if done % args.save_every < args.batch or done == len(todo):
                    api.upload_file(
                        repo_id=repo,
                        repo_type="dataset",
                        path_or_fileobj=local,
                        path_in_repo=cache_path,
                    )
        del model
        torch.cuda.empty_cache()

    if args.limit:
        bad = sum(1 for f in todo if "error" in cache[f])
        print(f"✓ smoke test: {len(todo) - bad}/{len(todo)} valid", file=sys.stderr)
        return

    stats: dict[str, Any] = {
        "teacher": args.model,
        "repeat_penalty": args.repeat_penalty,
        "seed": args.seed,
    }
    for split, names in splits.items():
        rows: dict[str, list[Any]] = {
            k: []
            for k in (
                "image",
                "file",
                "target",
                "expected",
                "teacher",
                *ATTRIBUTION_FIELDS,
            )
        }
        agg = {
            "images": 0,
            "invalid": 0,
            "kept_verified": 0,
            "kept_unverifiable": 0,
            "removed_hallucination": 0,
            "added_missed": 0,
        }
        for file in names:
            if "error" in cache[file]:
                agg["invalid"] += 1
                continue
            item = pool[index[file]]
            target, st = build_target(
                cache[file]["ingredients"], item["expected"], item["ignore"], vocabulary
            )
            for k, v in st.items():
                agg[k] += v
            agg["images"] += 1
            rows["image"].append({"bytes": jpeg(file), "path": file})
            rows["file"].append(file)
            rows["target"].append(
                json.dumps(
                    {"ingredients": target}, ensure_ascii=False, separators=(",", ":")
                )
            )
            rows["expected"].append(item["expected"])
            rows["teacher"].append(
                json.dumps(
                    cache[file]["ingredients"],
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
            )
            for k in ATTRIBUTION_FIELDS:
                rows[k].append(item[k])
        Dataset.from_dict(rows).cast_column("image", Image()).push_to_hub(
            repo, config_name="sft", split=split
        )
        stats[split] = agg
        print(f"✓ {split}: {agg}", file=sys.stderr)
    api.upload_file(
        repo_id=repo,
        repo_type="dataset",
        path_or_fileobj=json.dumps(stats, indent=2).encode(),
        path_in_repo="sft_stats.json",
    )
    render_dataset_card(repo)


if __name__ == "__main__":
    main()
