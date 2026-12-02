"""Validate, fix EXIF orientation, resize and re-encode uploads as JPEG."""

from __future__ import annotations

import io

from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/webp"}
_ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}  # MPO: multi-picture JPEG from some phones

Image.MAX_IMAGE_PIXELS = 40_000_000  # evita "decompression bombs"


class InvalidImage(ValueError):
    pass


def prepare_image(data: bytes, max_side: int) -> tuple[bytes, dict[str, int]]:
    """Return (jpeg_bytes, info) or raise InvalidImage."""
    try:
        with Image.open(io.BytesIO(data)) as probe:
            fmt = probe.format or ""
            probe.verify()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, SyntaxError) as e:
        raise InvalidImage("not a valid image") from e
    if fmt not in _ALLOWED_FORMATS:
        raise InvalidImage(f"Formato no soportado ({fmt or 'desconocido'}). Usa JPG, PNG o WebP")

    try:
        img: Image.Image = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img) or img
        original = img.size
        if img.mode not in ("RGB", "L"):
            background = Image.new("RGB", img.size, (255, 255, 255))
            rgba = img.convert("RGBA")
            background.paste(rgba, mask=rgba.split()[-1])
            img = background
        elif img.mode == "L":
            img = img.convert("RGB")
        img.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        img.save(out, format="JPEG", quality=85, optimize=True)
    except (OSError, ValueError, Image.DecompressionBombError) as e:
        raise InvalidImage("No se pudo procesar la imagen") from e

    jpeg = out.getvalue()
    return jpeg, {
        "original_w": original[0],
        "original_h": original[1],
        "w": img.size[0],
        "h": img.size[1],
        "bytes_in": len(data),
        "bytes_out": len(jpeg),
    }
