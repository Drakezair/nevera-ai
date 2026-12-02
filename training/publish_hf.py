"""Publish data and models to the Hugging Face Hub.

training/.venv/bin/python training/publish_hf.py dataset --repo luisandrademe/nevera-ingredients
training/.venv/bin/python training/publish_hf.py gguf --repo luisandrademe/nevera-vision-4b-GGUF --export training/runs/export/nevera-vision_4b
training/.venv/bin/python training/publish_hf.py cards --user luisandrademe
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

from huggingface_hub import DatasetCard, HfApi, hf_hub_download
from huggingface_hub.errors import EntryNotFoundError

ROOT = Path(__file__).resolve().parent.parent
POOL = ROOT / "training" / "data" / "pool"
EVAL = ROOT / "evals" / "dataset" / "openimages"
CARDS = ROOT / "training" / "cards"
ATTRIBUTION_FIELDS = ("title", "author", "author_url", "source_url", "license")
BASE_VISION = "qwen3-vl:4b-instruct"
FT_VISION = "nevera-vision:4b"


def labeled_split(folder: Path) -> Any:
    from datasets import Dataset, Image

    labels = json.loads((folder / "labels.json").read_text(encoding="utf-8"))
    with (folder / "ATTRIBUTION.csv").open(encoding="utf-8") as fh:
        credits = {row["file"]: row for row in csv.DictReader(fh)}
    rows: dict[str, list[Any]] = {
        k: [] for k in ("image", "file", "expected", "ignore", *ATTRIBUTION_FIELDS)
    }
    for file in sorted(k for k in labels if not k.startswith("_")):
        rows["image"].append(str(folder / file))
        rows["file"].append(file)
        rows["expected"].append(labels[file]["expected"])
        rows["ignore"].append(labels[file]["ignore"])
        for k in ATTRIBUTION_FIELDS:
            rows[k].append(credits[file][k])
    return Dataset.from_dict(rows).cast_column("image", Image()), labels["_vocabulary"]


def hub_json(repo: str, path: str) -> Any:
    try:
        return json.loads(
            Path(hf_hub_download(repo, path, repo_type="dataset")).read_text(
                encoding="utf-8"
            )
        )
    except EntryNotFoundError:
        return None


def render_dataset_card(repo: str) -> None:
    """Rebuild the card from what is on the Hub, keeping the config metadata."""
    meta = DatasetCard.load(repo).data
    sizes = {
        (info["config_name"], split["name"]): split["num_examples"]
        for info in (meta.dataset_info or [])
        for split in info.get("splits", [])
    }
    vocabulary = hub_json(repo, "vocabulary.json") or []
    stats = hub_json(repo, "sft_stats.json")
    text = (CARDS / "dataset.md").read_text(encoding="utf-8")
    values = {
        "pool": sizes.get(("pool", "train"), 0),
        "train": sizes.get(("sft", "train"), "pending"),
        "validation": sizes.get(("sft", "validation"), "pending"),
        "test": sizes.get(("eval", "test"), 0),
        "vocabulary": ", ".join(sorted(vocabulary)),
        "vocabulary_size": len(vocabulary),
        "teacher": stats["teacher"] if stats else "Qwen/Qwen3-VL-4B-Instruct",
        "stats": teacher_table(stats)
        if stats
        else "Pending: produced by the fine-tuning notebook.",
    }
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    meta.license = "other"
    meta.license_name = "cc-by-2.0-images-cc-by-4.0-annotations"
    meta.language = ["es"]
    meta.task_categories = ["image-text-to-text"]
    meta.tags = ["food", "ingredients", "open-images", "qwen3-vl", "lora"]
    meta.pretty_name = "Nevera AI ingredients"
    meta.size_categories = ["1K<n<10K"]
    DatasetCard(f"---\n{meta.to_yaml()}\n---\n\n{text}").push_to_hub(
        repo, repo_type="dataset"
    )


def publish_dataset(repo: str, private: bool) -> None:
    api = HfApi()
    api.create_repo(repo, repo_type="dataset", private=private, exist_ok=True)
    pool, vocabulary = labeled_split(POOL)
    test, _ = labeled_split(EVAL)
    pool.push_to_hub(repo, config_name="pool", split="train")
    test.push_to_hub(repo, config_name="eval", split="test")
    api.upload_file(
        repo_id=repo,
        repo_type="dataset",
        path_or_fileobj=json.dumps(sorted(vocabulary), ensure_ascii=False).encode(),
        path_in_repo="vocabulary.json",
    )
    render_dataset_card(repo)
    print(f"✓ https://huggingface.co/datasets/{repo}")


def publish_gguf(repo: str, export: Path, private: bool) -> None:
    api = HfApi()
    api.create_repo(repo, private=private, exist_ok=True)
    for f in sorted(export.glob("*.gguf")):
        api.upload_file(
            repo_id=repo,
            path_or_fileobj=f,
            path_in_repo=f.name,
            commit_message=f"Upload {f.name}",
        )
    modelfile = "\n".join(
        f"FROM ./{Path(line.split(maxsplit=1)[1]).name}"
        if line.startswith("FROM ")
        else line
        for line in (export / "Modelfile").read_text(encoding="utf-8").splitlines()
    )
    api.upload_file(
        repo_id=repo,
        path_or_fileobj=(modelfile + "\n").encode(),
        path_in_repo="Modelfile",
    )
    print(f"✓ https://huggingface.co/{repo}")


def results_table() -> str:
    sys.path.insert(0, str(ROOT / "backend"))
    from app.services.evals_store import load_runs

    runs = {
        (r["vision_model"], r.get("dataset")): r["vision"]
        for r in load_runs(ROOT / "evals" / "results")
        if r.get("vision")
    }
    if (FT_VISION, "openimages") not in runs:
        return "Pending: the GGUF is scored with Ollama after export."
    lines = [
        (
            "Served with Ollama (Q4_K_M) on a 16 GB M4 Mac. `openimages`: 85 real photos; "
            "`synthetic`: 6 generated fridge photos."
        ),
        "",
        "| Model | Dataset | Precision | Recall | F1 | Failed | Out-of-vocabulary / photo | p50 |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for dataset in ("openimages", "synthetic"):
        for model, label in ((BASE_VISION, "base"), (FT_VISION, "**fine-tuned**")):
            v = runs.get((model, dataset))
            if not v:
                continue
            oov = v.get("oov_per_image")
            lines.append(
                f"| {label} | {dataset} | {v['precision']:.3f} | {v['recall']:.3f} | {v['f1']:.3f} | "
                f"{v.get('errors', 0)} | {'—' if oov is None else oov} | {v['latency_ms']['p50'] / 1000:.1f} s |"
            )
    return "\n".join(lines)


def hub_text(repo: str, path: str, repo_type: str = "model") -> str | None:
    try:
        return Path(hf_hub_download(repo, path, repo_type=repo_type)).read_text(
            encoding="utf-8"
        )
    except EntryNotFoundError:
        return None


def hyperparameters_table(summary: dict[str, Any]) -> str:
    rows = [
        (
            "LoRA rank / alpha / dropout",
            f"{summary['rank']} / {summary['alpha']} / 0.05",
        ),
        (
            "Target modules",
            "q, k, v, o, gate, up, down projections of the language model",
        ),
        ("Trainable parameters", f"{summary['trainable_params'] / 1e6:.1f} M"),
        ("Train / validation photos", f"{summary['train']} / {summary['val']}"),
        ("Epochs / optimizer steps", f"{summary['epochs']:g} / {summary['steps']}"),
        ("Batch", f"1 photo × {summary['grad_accum']} gradient accumulation"),
        (
            "Optimizer",
            f"AdamW, lr {summary['lr']:g}, 5% warmup, cosine decay, gradient clipping 1.0",
        ),
        ("Image size", f"up to {summary['max_pixels']:,} pixels (768 × 768)"),
        (
            "Precision",
            "fp16 with fp32 LoRA weights" if "T4" in summary["device"] else "bf16",
        ),
        ("Hardware", f"1 × {summary['device']} (Kaggle, free tier)"),
        ("Training time", f"{summary['minutes']:.0f} min"),
    ]
    return "\n".join(
        [
            "| Hyperparameter | Value |",
            "|---|---|",
            *(f"| {k} | {v} |" for k, v in rows),
        ]
    )


def checkpoints_table(log: str) -> str:
    rows = [r for r in map(json.loads, log.splitlines()) if "val_loss" in r]
    return "\n".join(
        [
            "| Step | Train loss | Validation loss |",
            "|---:|---:|---:|",
            *(
                f"| {r['step']} | {r.get('train_loss', '—')} | {r['val_loss']}"
                f"{' (best)' if r is min(rows, key=lambda x: x['val_loss']) else ''} |"
                for r in rows
            ),
        ]
    )


def teacher_table(stats: dict[str, Any]) -> str:
    keys = [
        ("images", "Photos used"),
        ("invalid", "Invalid JSON, skipped"),
        ("kept_verified", "Verified items kept"),
        ("kept_unverifiable", "Unverifiable items kept"),
        ("removed_hallucination", "Hallucinations removed"),
        ("added_missed", "Missed items added"),
    ]
    return "\n".join(
        [
            (
                f"Corrections applied to the teacher answers ({stats['teacher']}, greedy, "
                f"`repetition_penalty` {stats['repeat_penalty']}):"
            ),
            "",
            "| | Train | Validation |",
            "|---|---:|---:|",
            *(
                f"| {label} | {stats['train'][k]} | {stats['validation'][k]} |"
                for k, label in keys
            ),
        ]
    )


def files_table(api: HfApi, repo: str) -> str:
    rows = ["| File | Size | Contents |", "|---|---:|---|"]
    for f in api.list_repo_tree(repo):
        if f.path in ("README.md", ".gitattributes"):
            continue
        size = getattr(f, "size", 0) or 0
        if f.path.startswith("mmproj"):
            what = "Vision encoder and projector, f16"
        elif f.path.endswith(".gguf"):
            what = "Language model with the merged LoRA, Q4_K_M"
        else:
            what = "Ollama recipe: both GGUF files, renderer and parser"
        human = f"{size / 1e9:.2f} GB" if size > 1e8 else f"{size / 1e3:.1f} kB"
        rows.append(f"| `{f.path}` | {human} | {what} |")
    return "\n".join(rows)


def publish_cards(user: str) -> None:
    api = HfApi()
    dataset, adapter, gguf = (
        f"{user}/nevera-ingredients",
        f"{user}/nevera-vision-4b-lora",
        f"{user}/nevera-vision-4b-GGUF",
    )
    pending = "Pending."
    summary_text = hub_text(adapter, "training/summary.json")
    summary = json.loads(summary_text) if summary_text else None
    log = hub_text(adapter, "training/log.jsonl")
    stats_text = hub_text(dataset, "sft_stats.json", "dataset")
    values = {
        "dataset": dataset,
        "adapter": adapter,
        "gguf": gguf,
        "trainable": f"{summary['trainable_params'] / 1e6:.1f} M"
        if summary
        else pending,
        "hyperparameters": hyperparameters_table(summary) if summary else pending,
        "checkpoints": checkpoints_table(log) if log else pending,
        "teacher_stats": teacher_table(json.loads(stats_text)) if stats_text else "",
        "results": results_table(),
    }

    def render(name: str, extra: dict[str, str] | None = None) -> bytes:
        text = (CARDS / name).read_text(encoding="utf-8")
        for k, v in {**values, **(extra or {})}.items():
            text = text.replace("{{" + k + "}}", v)
        return text.encode()

    api.upload_file(
        repo_id=adapter,
        path_or_fileobj=render("model.md"),
        path_in_repo="README.md",
        commit_message="Update model card",
    )
    print(f"✓ https://huggingface.co/{adapter}")
    if api.repo_exists(gguf):
        api.upload_file(
            repo_id=gguf,
            path_or_fileobj=render("gguf.md", {"files": files_table(api, gguf)}),
            path_in_repo="README.md",
            commit_message="Update model card",
        )
        print(f"✓ https://huggingface.co/{gguf}")


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("dataset")
    d.add_argument("--repo", required=True)
    g = sub.add_parser("gguf")
    g.add_argument("--repo", required=True)
    g.add_argument("--export", type=Path, required=True)
    for p in (d, g):
        p.add_argument("--private", action="store_true")
    c = sub.add_parser("cards")
    c.add_argument("--user", required=True)
    args = ap.parse_args()
    if args.cmd == "dataset":
        publish_dataset(args.repo, args.private)
    elif args.cmd == "gguf":
        publish_gguf(args.repo, args.export, args.private)
    else:
        publish_cards(args.user)


if __name__ == "__main__":
    main()
