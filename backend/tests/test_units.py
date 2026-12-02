import asyncio
import io

import httpx
import pytest
from PIL import Image

from app.config import Settings
from app.llm import LLMBadOutput, LLMUnavailable
from app.llm.ollama import OllamaClient
from app.queue import InferenceQueue, QueueFull
from app.services.images import InvalidImage, prepare_image
from tests.conftest import jpeg_bytes


def test_prepare_image_resizes_and_converts() -> None:
    buf = io.BytesIO()
    Image.new("RGBA", (2000, 1000), (255, 0, 0, 128)).save(buf, format="PNG")
    jpeg, info = prepare_image(buf.getvalue(), 768)
    img = Image.open(io.BytesIO(jpeg))
    assert img.format == "JPEG" and max(img.size) == 768
    assert info["original_w"] == 2000


def test_prepare_image_applies_exif_rotation() -> None:
    img = Image.new("RGB", (400, 200), "blue")
    exif = img.getexif()
    exif[0x0112] = 6  # rotar 90°
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    jpeg, _ = prepare_image(buf.getvalue(), 768)
    assert Image.open(io.BytesIO(jpeg)).size == (200, 400)


def test_prepare_image_rejects_garbage_and_gif() -> None:
    with pytest.raises(InvalidImage):
        prepare_image(b"definitivamente no", 768)
    buf = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buf, format="GIF")
    with pytest.raises(InvalidImage):
        prepare_image(buf.getvalue(), 768)


async def test_queue_rejects_when_full() -> None:
    q = InferenceQueue(max_concurrent=1, max_queue=0)
    async with q.slot() as ahead:
        assert ahead == 0
        with pytest.raises(QueueFull) as exc:
            async with q.slot():
                pass
        assert exc.value.position == 1
    async with q.slot():
        pass


async def test_queue_serializes() -> None:
    q = InferenceQueue(max_concurrent=1, max_queue=5)
    running = 0
    peak = 0

    async def job() -> None:
        nonlocal running, peak
        async with q.slot():
            running += 1
            peak = max(peak, running)
            await asyncio.sleep(0.01)
            running -= 1

    await asyncio.gather(*(job() for _ in range(4)))
    assert peak == 1 and q.waiting == 0 and q.active == 0


def _ollama(handler: object) -> OllamaClient:
    return OllamaClient(
        Settings(llm_mode="ollama", ollama_url="http://mac:11434"), transport=httpx.MockTransport(handler)
    )  # type: ignore[arg-type]


async def test_ollama_payload_and_metrics() -> None:
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        seen.update(json.loads(request.content))
        return httpx.Response(
            200,
            json={
                "message": {
                    "role": "assistant",
                    "content": '{"ingredients": [{"name": "huevo", "confidence": "alta"}]}',
                },
                "eval_count": 100,
                "eval_duration": 2_000_000_000,
                "prompt_eval_count": 50,
                "load_duration": 5_000_000,
            },
        )

    c = _ollama(handler)
    res = await c.detect_ingredients(jpeg_bytes((50, 50)))
    assert seen["stream"] is False
    assert seen["model"] == "qwen3-vl:4b-instruct"
    assert isinstance(seen["format"], dict) and "properties" in seen["format"]  # JSON Schema
    assert seen["keep_alive"] == "30m"
    assert seen["messages"][1]["images"]  # type: ignore[index]
    assert seen["options"] == {"temperature": 0.1, "num_predict": 1024, "repeat_penalty": 1.1}
    assert res.data.ingredients[0].name == "huevo"
    assert res.metrics.tokens_per_second == 50.0
    await c.aclose()


async def test_ollama_errors_map_to_custom_exceptions() -> None:
    def refused(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    with pytest.raises(LLMUnavailable):
        await _ollama(refused).detect_ingredients(b"x")

    with pytest.raises(LLMUnavailable, match="not pulled"):
        await _ollama(lambda r: httpx.Response(404, json={"error": "model not found"})).detect_ingredients(b"x")

    bad = lambda r: httpx.Response(200, json={"message": {"content": "esto no es json"}})  # noqa: E731
    with pytest.raises(LLMBadOutput):
        await _ollama(bad).detect_ingredients(b"x")


async def test_ollama_health() -> None:
    tags = {"models": [{"name": "qwen3-vl:4b-instruct", "model": "qwen3-vl:4b-instruct"}]}
    h = await _ollama(lambda r: httpx.Response(200, json=tags)).health()
    assert h["status"] == "degraded"
    assert h["models_present"] == {"qwen3-vl:4b-instruct": True, "qwen2.5:3b": False}

    def down(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("t")

    assert (await _ollama(down).health())["status"] == "down"
