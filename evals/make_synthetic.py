"""Generate a small synthetic dataset of food illustrations drawn with Pillow."""

from __future__ import annotations

import json
import random
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).parent / "dataset" / "synthetic"
W, H = 1024, 1280
Draw = ImageDraw.ImageDraw


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def huevo(d: Draw, x: int, y: int) -> None:
    for i in range(3):
        d.ellipse(
            [x + i * 55, y + 40, x + i * 55 + 48, y + 105],
            fill="#f6efe2",
            outline="#c9b99a",
            width=3,
        )
    d.rectangle([x - 8, y + 85, x + 168, y + 130], fill="#b9a27c")


def tomate(d: Draw, x: int, y: int) -> None:
    for i in range(2):
        cx = x + i * 80
        d.ellipse(
            [cx, y + 30, cx + 75, y + 100], fill="#d8342b", outline="#9e1f17", width=3
        )
        d.polygon(
            [(cx + 37, y + 28), (cx + 27, y + 42), (cx + 47, y + 42)], fill="#2f7d32"
        )


def limon(d: Draw, x: int, y: int) -> None:
    for i in range(2):
        cx = x + i * 85
        d.ellipse(
            [cx, y + 40, cx + 80, y + 95], fill="#f2d43b", outline="#c4a91f", width=3
        )


def zanahoria(d: Draw, x: int, y: int) -> None:
    for i in range(3):
        cx = x + i * 40
        d.polygon(
            [(cx, y + 20), (cx + 28, y + 20), (cx + 14, y + 130)],
            fill="#ee7d22",
            outline="#b65a10",
        )
        d.line([(cx + 14, y + 20), (cx + 6, y), (cx + 22, y)], fill="#3d8b37", width=5)


def leche(d: Draw, x: int, y: int) -> None:
    d.rectangle([x, y, x + 90, y + 150], fill="#ffffff", outline="#8aa4c8", width=4)
    d.polygon(
        [(x, y), (x + 45, y - 30), (x + 90, y)], fill="#e8eef7", outline="#8aa4c8"
    )
    d.rectangle([x + 5, y + 55, x + 85, y + 95], fill="#2e6fd6")
    d.text((x + 10, y + 62), "LECHE", font=_font(22), fill="white")


def queso(d: Draw, x: int, y: int) -> None:
    d.polygon(
        [(x, y + 110), (x + 150, y + 110), (x + 150, y + 50)],
        fill="#f4c542",
        outline="#c79a1d",
        width=3,
    )
    for cx, cy in ((x + 110, y + 85), (x + 130, y + 98), (x + 95, y + 100)):
        d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill="#d9a92b")


def manzana(d: Draw, x: int, y: int) -> None:
    for i in range(2):
        cx = x + i * 85
        d.ellipse(
            [cx, y + 30, cx + 78, y + 105], fill="#c8202f", outline="#7f1520", width=3
        )
        d.line([(cx + 39, y + 32), (cx + 44, y + 15)], fill="#5b3a1e", width=5)
        d.ellipse([cx + 44, y + 12, cx + 64, y + 24], fill="#3d8b37")


def yogur(d: Draw, x: int, y: int) -> None:
    for i in range(2):
        cx = x + i * 75
        d.polygon(
            [(cx, y + 30), (cx + 65, y + 30), (cx + 58, y + 120), (cx + 7, y + 120)],
            fill="#fbfbfb",
            outline="#9bb7d4",
            width=3,
        )
        d.rectangle([cx, y + 22, cx + 65, y + 32], fill="#e2574c")
        d.text((cx + 6, y + 60), "YOGUR", font=_font(15), fill="#355c8a")


def lechuga(d: Draw, x: int, y: int) -> None:
    for r, c in ((65, "#6fb83f"), (48, "#8fd055"), (28, "#b4e27e")):
        d.ellipse(
            [x + 70 - r, y + 70 - r, x + 70 + r, y + 70 + r],
            fill=c,
            outline="#3f7d1f",
            width=2,
        )


def mantequilla(d: Draw, x: int, y: int) -> None:
    d.rectangle(
        [x, y + 50, x + 150, y + 110], fill="#fff1a8", outline="#c9b24a", width=3
    )
    d.text((x + 8, y + 68), "MANTEQUILLA", font=_font(17), fill="#8a6d00")


ITEMS: dict[str, Callable[[Draw, int, int], None]] = {
    "huevo": huevo,
    "tomate": tomate,
    "limón": limon,
    "zanahoria": zanahoria,
    "leche": leche,
    "queso": queso,
    "manzana": manzana,
    "yogur": yogur,
    "lechuga": lechuga,
    "mantequilla": mantequilla,
}


def fridge(items: list[str], seed: int) -> Image.Image:
    rnd = random.Random(seed)
    img = Image.new("RGB", (W, H), "#dfe7ec")
    d = ImageDraw.Draw(img)
    d.rectangle([40, 40, W - 40, H - 40], fill="#f4f8fa", outline="#9fb1bc", width=8)
    shelves = [330, 620, 910]
    for sy in shelves:
        d.rectangle([60, sy, W - 60, sy + 14], fill="#c4d3dc")
    slots = [(x, sy - 170) for sy in [*shelves, H - 60] for x in (110, 400, 690)]
    rnd.shuffle(slots)
    for name, (x, y) in zip(items, slots, strict=False):
        ITEMS[name](d, x + rnd.randint(-20, 20), y + rnd.randint(-10, 10))
    return img


SCENES = [
    ["huevo", "leche", "tomate", "queso"],
    ["limón", "zanahoria", "yogur", "lechuga", "mantequilla"],
    ["manzana", "leche", "huevo", "zanahoria", "queso", "tomate"],
    ["lechuga", "tomate", "limón"],
    ["yogur", "manzana", "mantequilla", "huevo"],
    ["queso", "leche", "zanahoria", "limón", "lechuga", "tomate", "huevo"],
]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    labels: dict[str, list[str]] = {}
    for i, scene in enumerate(SCENES, start=1):
        name = f"sintetica-{i:02d}.jpg"
        fridge(scene, seed=i).save(OUT / name, quality=88)
        labels[name] = scene
    (OUT / "labels.json").write_text(
        json.dumps(labels, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"{len(labels)} images in {OUT}")


if __name__ == "__main__":
    main()
