"""Build an ingredient dataset from Open Images V7.

Only CC BY 2.0 images are kept; annotations are CC BY 4.0 (Google). Labels are
human-verified, so each image gets:

    expected  vocabulary classes verified present (not only in a depiction)
    ignore    vocabulary classes never verified for that image (not scored)

Outputs (git-ignored):
    evals/dataset/openimages/   eval set from the OI validation split
    training/data/pool/         training pool from the OI test split
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "training" / "data" / "_cache"
CC_BY_2 = "https://creativecommons.org/licenses/by/2.0/"
S3 = "https://open-images-dataset.s3.amazonaws.com/{split}/{id}.jpg"
CSV_URLS = {
    "bbox": "https://storage.googleapis.com/openimages/v5/{split}-annotations-bbox.csv",
    "labels": "https://storage.googleapis.com/openimages/v5/{split}-annotations-human-imagelabels-boxable.csv",
    "images": "https://storage.googleapis.com/openimages/2018_04/{split}/{split}-images-with-rotation.csv",
}

# Open Images boxable food classes -> canonical Spanish name used by the backend.
VOCAB: dict[str, str] = {
    "/m/014j1m": "manzana",
    "/m/047v4b": "alcachofa",
    "/m/09qck": "plátano",
    "/m/0jg57": "pimiento",
    "/m/09728": "pan",
    "/m/0hkxq": "brócoli",
    "/m/0fbw6": "repollo",
    "/m/0kpt_": "melón",
    "/m/0fj52s": "zanahoria",
    "/m/01nkt": "queso",
    "/m/0djtd": "coco",
    "/m/043nyj": "higo",
    "/m/015x4r": "pepino",
    "/m/033cnk": "huevo",
    "/m/0cjs7": "espárrago",
    "/m/0388q": "uva",
    "/m/0hqkz": "pomelo",
    "/m/09k_b": "limón",
    "/m/0fldg": "mango",
    "/m/04zpv": "leche",
    "/m/052sf": "champiñón",
    "/m/0cyhj_": "naranja",
    "/m/0dj6p": "durazno",
    "/m/061_f": "pera",
    "/m/0fp6w": "piña",
    "/m/0jwn_": "granada",
    "/m/05vtc": "papa",
    "/m/05zsy": "calabaza",
    "/m/015x5n": "rábano",
    "/m/07fbm7": "fresa",
    "/m/07j87": "tomate",
    "/m/0kpqd": "sandía",
    "/m/027pcv": "calabacín",
    "/m/0ll1f78": "camarón",
}


# Pairs annotators label interchangeably; scored as one alternative ("naranja|pomelo").
CONFUSABLE = [{"naranja", "pomelo"}, {"pepino", "calabacín"}, {"calabaza", "melón"}]


def group_names(names: set[str]) -> list[str]:
    """{"naranja", "pomelo", "pan"} -> ["naranja|pomelo", "pan"]."""
    out: list[str] = []
    rest = set(names)
    for grp in CONFUSABLE:
        if rest & grp:
            out.append("|".join(sorted(grp, key=lambda n: (n not in names, n))))
            rest -= grp
    return sorted(out + sorted(rest))


def fetch_csv(kind: str, split: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{split}-{kind}.csv"
    if not path.exists():
        url = CSV_URLS[kind].format(split=split)
        print(f"  ↓ {url}", file=sys.stderr)
        tmp = path.with_suffix(".part")
        urllib.request.urlretrieve(url, tmp)
        tmp.rename(path)
    return path


def collect(split: str, min_items: int) -> list[dict]:
    """Unrotated CC BY 2.0 images with at least ``min_items`` real ingredients."""
    positive: dict[str, set[str]] = defaultdict(set)
    verified: dict[str, set[str]] = defaultdict(set)
    with fetch_csv("labels", split).open(newline="") as f:
        for row in csv.DictReader(f):
            if row["LabelName"] in VOCAB:
                verified[row["ImageID"]].add(row["LabelName"])
                if row["Confidence"] == "1":
                    positive[row["ImageID"]].add(row["LabelName"])

    real_box: dict[str, set[str]] = defaultdict(set)
    with fetch_csv("bbox", split).open(newline="") as f:
        for row in csv.DictReader(f):
            if row["LabelName"] in VOCAB:
                verified[row["ImageID"]].add(row["LabelName"])
                if row["IsDepiction"] != "1":
                    real_box[row["ImageID"]].add(row["LabelName"])

    candidates = {
        i
        for i, s in real_box.items()
        if len(group_names({VOCAB[c] for c in s})) >= min_items
    }
    meta: dict[str, dict[str, str]] = {}
    with fetch_csv("images", split).open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            rid = row["ImageID"]
            if (
                rid in candidates
                and row["License"] == CC_BY_2
                and row["Rotation"] in ("", "0.0", "0")
            ):
                meta[rid] = row

    out = []
    for rid, row in meta.items():
        present = real_box[rid]
        depiction_only = positive[rid] - present
        unverified = set(VOCAB) - verified[rid]
        out.append(
            {
                "id": rid,
                "expected": group_names({VOCAB[c] for c in present}),
                "ignore": sorted(
                    {VOCAB[c] for c in unverified | depiction_only}
                    - {VOCAB[c] for c in present}
                ),
                "author": row["Author"],
                "author_url": row["AuthorProfileURL"],
                "source_url": row["OriginalLandingURL"],
                "license": row["License"],
                "title": row["Title"],
            }
        )
    return sorted(out, key=lambda r: r["id"])


def download(split: str, item: dict, dest: Path, max_side: int) -> bool:
    path = dest / f"{item['id']}.jpg"
    if path.exists():
        return True
    try:
        with urllib.request.urlopen(
            S3.format(split=split, id=item["id"]), timeout=60
        ) as r:
            img = Image.open(io.BytesIO(r.read())).convert("RGB")
        img.thumbnail((max_side, max_side))
        img.save(path, "JPEG", quality=90)
        return True
    except Exception as e:  # noqa: BLE001
        print(f"  ✗ {item['id']}: {e}", file=sys.stderr)
        return False


def build(
    split: str,
    dest: Path,
    n: int,
    min_items: int,
    seed: int,
    max_side: int,
    description: str,
) -> None:
    print(f"→ {split}: images with >= {min_items} ingredients", file=sys.stderr)
    items = collect(split, min_items)
    random.Random(seed).shuffle(items)
    print(
        f"  {len(items)} CC BY 2.0 candidates, downloading {min(n, len(items))}",
        file=sys.stderr,
    )
    dest.mkdir(parents=True, exist_ok=True)
    chosen: list[dict] = []
    pending = items
    while len(chosen) < n and pending:
        batch, pending = pending[: n - len(chosen)], pending[n - len(chosen) :]
        with ThreadPoolExecutor(8) as ex:
            ok = list(ex.map(lambda it: download(split, it, dest, max_side), batch))
        chosen += [it for it, good in zip(batch, ok, strict=True) if good]

    chosen.sort(key=lambda r: r["id"])
    labels: dict[str, object] = {
        "_meta": {
            "source": f"Open Images V7, split '{split}' (https://storage.googleapis.com/openimages/web/index.html)",
            "images_license": "CC BY 2.0 per image, see ATTRIBUTION.csv",
            "annotations_license": "CC BY 4.0, Google LLC",
            "description": description,
            "scoring": "expected = verified present; ignore = unverified (not scored)",
        },
        "_vocabulary": sorted(set(VOCAB.values())),
    }
    for it in chosen:
        labels[f"{it['id']}.jpg"] = {"expected": it["expected"], "ignore": it["ignore"]}
    (dest / "labels.json").write_text(
        json.dumps(labels, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    with (dest / "ATTRIBUTION.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "title", "author", "author_url", "source_url", "license"])
        for it in chosen:
            w.writerow(
                [
                    f"{it['id']}.jpg",
                    it["title"],
                    it["author"],
                    it["author_url"],
                    it["source_url"],
                    it["license"],
                ]
            )
    counts: dict[str, int] = defaultdict(int)
    for it in chosen:
        for name in it["expected"]:
            counts[name.split("|")[0]] += 1
    top = ", ".join(
        f"{k} {v}" for k, v in sorted(counts.items(), key=lambda kv: -kv[1])[:12]
    )
    print(
        f"✓ {len(chosen)} images in {dest.relative_to(ROOT)} · top: {top}",
        file=sys.stderr,
    )


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("--eval", type=int, default=150, help="Eval images")
    ap.add_argument("--pool", type=int, default=1500, help="Training pool images")
    ap.add_argument(
        "--eval-min-items",
        type=int,
        default=2,
        help="Minimum ingredients per eval image",
    )
    ap.add_argument(
        "--pool-min-items",
        type=int,
        default=1,
        help="Minimum ingredients per pool image",
    )
    ap.add_argument("--max-side", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    build(
        "validation",
        ROOT / "evals" / "dataset" / "openimages",
        args.eval,
        args.eval_min_items,
        args.seed,
        args.max_side,
        "Eval set, never used for training.",
    )
    build(
        "test",
        ROOT / "training" / "data" / "pool",
        args.pool,
        args.pool_min_items,
        args.seed,
        args.max_side,
        "Training pool; build_sft.py splits train/val.",
    )


if __name__ == "__main__":
    main()
