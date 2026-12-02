"""Publish the dataset and the exported model to the Hugging Face Hub.

training/.venv/bin/python training/publish_hf.py dataset --repo luisandrademe/nevera-ingredients
training/.venv/bin/python training/publish_hf.py gguf --repo luisandrademe/nevera-vision-4b-GGUF --export training/runs/export/nevera-vision_4b
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

from huggingface_hub import DatasetCard, HfApi

ROOT = Path(__file__).resolve().parent.parent
SFT = ROOT / "training" / "data" / "sft"
POOL = ROOT / "training" / "data" / "pool"
EVAL = ROOT / "evals" / "dataset" / "openimages"
CARDS = ROOT / "training" / "cards"
ATTRIBUTION_FIELDS = ("title", "author", "author_url", "source_url", "license")


def attribution(folder: Path) -> dict[str, dict[str, str]]:
    with (folder / "ATTRIBUTION.csv").open(encoding="utf-8") as fh:
        return {
            row["file"]: {k: row[k] for k in ATTRIBUTION_FIELDS}
            for row in csv.DictReader(fh)
        }


def sft_split(name: str, credits: dict[str, dict[str, str]]) -> Any:
    from datasets import Dataset, Image

    rows: dict[str, list[Any]] = {
        k: []
        for k in ("image", "file", "target", "expected", "teacher", *ATTRIBUTION_FIELDS)
    }
    for line in (SFT / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        file = Path(row["image"]).name
        rows["image"].append(str(SFT / row["image"]))
        rows["file"].append(file)
        rows["target"].append(
            json.dumps(row["target"], ensure_ascii=False, separators=(",", ":"))
        )
        rows["expected"].append(row["expected"])
        rows["teacher"].append(
            json.dumps(row["teacher"], ensure_ascii=False, separators=(",", ":"))
        )
        for k in ATTRIBUTION_FIELDS:
            rows[k].append(credits[file][k])
    return Dataset.from_dict(rows).cast_column("image", Image())


def eval_split() -> Any:
    from datasets import Dataset, Image

    labels = json.loads((EVAL / "labels.json").read_text(encoding="utf-8"))
    credits = attribution(EVAL)
    rows: dict[str, list[Any]] = {
        k: [] for k in ("image", "file", "expected", "ignore", *ATTRIBUTION_FIELDS)
    }
    for file in sorted(k for k in labels if not k.startswith("_")):
        rows["image"].append(str(EVAL / file))
        rows["file"].append(file)
        rows["expected"].append(labels[file]["expected"])
        rows["ignore"].append(labels[file]["ignore"])
        for k in ATTRIBUTION_FIELDS:
            rows[k].append(credits[file][k])
    return Dataset.from_dict(rows).cast_column("image", Image()), labels["_vocabulary"]


def render(template: str, **values: Any) -> str:
    text = (CARDS / template).read_text(encoding="utf-8")
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", str(v))
    return text


def publish_dataset(repo: str, private: bool) -> None:
    api = HfApi()
    api.create_repo(repo, repo_type="dataset", private=private, exist_ok=True)
    credits = attribution(POOL)
    train, val = sft_split("train", credits), sft_split("val", credits)
    test, vocabulary = eval_split()
    train.push_to_hub(repo, config_name="sft", split="train")
    val.push_to_hub(repo, config_name="sft", split="validation")
    test.push_to_hub(repo, config_name="eval", split="test")
    stats = json.loads((SFT / "stats.json").read_text(encoding="utf-8"))
    card = render(
        "dataset.md",
        train=len(train),
        validation=len(val),
        test=len(test),
        vocabulary=", ".join(sorted(vocabulary)),
        vocabulary_size=len(vocabulary),
        teacher=stats["teacher"],
        stats=json.dumps({k: stats[k] for k in ("train", "val")}, indent=2),
    )
    meta = DatasetCard.load(repo).data
    meta.license = "other"
    meta.license_name = "cc-by-2.0-images-cc-by-4.0-annotations"
    meta.language = ["es"]
    meta.task_categories = ["image-text-to-text"]
    meta.tags = ["food", "ingredients", "open-images", "qwen3-vl", "lora"]
    meta.pretty_name = "Nevera AI ingredients"
    meta.size_categories = ["n<1K"]
    DatasetCard(f"---\n{meta.to_yaml()}\n---\n\n{card}").push_to_hub(repo)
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
    modelfile = (export / "Modelfile").read_text(encoding="utf-8")
    modelfile = "\n".join(
        f"FROM ./{Path(line.split(maxsplit=1)[1]).name}"
        if line.startswith("FROM ")
        else line
        for line in modelfile.splitlines()
    )
    api.upload_file(
        repo_id=repo,
        path_or_fileobj=(modelfile + "\n").encode(),
        path_in_repo="Modelfile",
    )
    card = CARDS / "gguf.md"
    if card.exists():
        api.upload_file(repo_id=repo, path_or_fileobj=card, path_in_repo="README.md")
    print(f"✓ https://huggingface.co/{repo}")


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
    args = ap.parse_args()
    if args.cmd == "dataset":
        publish_dataset(args.repo, args.private)
    else:
        publish_gguf(args.repo, args.export, args.private)


if __name__ == "__main__":
    main()
