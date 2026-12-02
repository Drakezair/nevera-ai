from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx

from app.config import Settings
from app.llm import LLMBadOutput, LLMResult, LLMUnavailable
from app.llm.mock import MockClient
from app.schemas import Preferences, RecipesLLM, VisionLLM
from tests.conftest import jpeg_bytes, make_settings

Factory = Callable[..., Any]


class DownClient(MockClient):
    async def detect_ingredients(self, jpeg: bytes) -> LLMResult[VisionLLM]:
        raise LLMUnavailable("connect refused")

    async def generate_recipes(
        self, ingredients: list[str], prefs: Preferences, retry_hint: str | None = None
    ) -> LLMResult[RecipesLLM]:
        raise LLMUnavailable("timeout")

    async def health(self) -> dict[str, Any]:
        return {"status": "down", "error": "ConnectError"}


class FlakyClient(MockClient):
    """Invalid JSON first, valid on retry."""

    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.calls = 0

    async def generate_recipes(
        self, ingredients: list[str], prefs: Preferences, retry_hint: str | None = None
    ) -> LLMResult[RecipesLLM]:
        self.calls += 1
        if self.calls == 1:
            raise LLMBadOutput("not json")
        assert retry_hint
        return await super().generate_recipes(ingredients, prefs, retry_hint)


class SlowClient(MockClient):
    def __init__(self, settings: Settings) -> None:
        super().__init__(settings)
        self.release = asyncio.Event()

    async def detect_ingredients(self, jpeg: bytes) -> LLMResult[VisionLLM]:
        await self.release.wait()
        return await super().detect_ingredients(jpeg)


def upload(data: bytes | None = None, ctype: str = "image/jpeg") -> dict[str, Any]:
    return {"files": {"image": ("nevera.jpg", data if data is not None else jpeg_bytes(), ctype)}}


async def test_health(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["llm"]["status"] == "up"
    assert body["redis"] == "up"
    assert body["models"] == {"vision": "qwen3-vl:4b-instruct", "text": "qwen2.5:3b"}


async def test_analyze_returns_normalized_ingredients(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/analyze", **upload())
    assert r.status_code == 200, r.text
    body = r.json()
    names = [i["name"] for i in body["ingredients"]]
    assert names and len(names) == len(set(names))
    assert all(n == n.lower() for n in names)
    assert not {"estante", "botella"} & set(names)
    assert body["model"].startswith("mock/")
    assert {"resize", "inference", "queue_wait"} <= body["timings_ms"].keys()
    assert r.headers["x-request-id"]


async def test_analyze_accepts_png_and_webp(client: httpx.AsyncClient) -> None:
    for fmt, ctype in (("PNG", "image/png"), ("WEBP", "image/webp")):
        r = await client.post("/api/analyze", **upload(jpeg_bytes(fmt=fmt), ctype))
        assert r.status_code == 200, (fmt, r.text)


async def test_rejects_wrong_content_type(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/analyze", **upload(b"hola", "text/plain"))
    assert r.status_code == 415


async def test_rejects_fake_image(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/analyze", **upload(b"no soy una imagen" * 10, "image/jpeg"))
    assert r.status_code == 415
    assert "image" in r.json()["detail"]


async def test_rejects_huge_file(client: httpx.AsyncClient) -> None:
    big = b"\xff\xd8\xff" + b"0" * (1024 * 1024 + 10)  # > MAX_UPLOAD_MB=1
    r = await client.post("/api/analyze", **upload(big))
    assert r.status_code == 413


async def test_rejects_empty_file(client: httpx.AsyncClient) -> None:
    r = await client.post("/api/analyze", **upload(b""))
    assert r.status_code == 400


async def test_recipes_end_to_end(client: httpx.AsyncClient) -> None:
    payload = {
        "ingredients": ["huevos", "tomate", "cebolla", "queso", "papa"],
        "prefs": {"diet": "vegetariana", "max_minutes": 40, "servings": 2},
    }
    r = await client.post("/api/recipes", json=payload)
    assert r.status_code == 200, r.text
    body = r.json()
    assert 1 <= len(body["recipes"]) <= 3
    for rec in body["recipes"]:
        assert rec["minutes"] <= 40
        assert not {"huevo", "tomate", "cebolla", "queso", "papa"} & set(rec["missing"])
    # The mock makes typical small-model mistakes; validation must fix them.
    assert body["validation"]["missing_fixed"] >= 1
    assert body["validation"]["discarded"]
    assert body["metrics"]["model"]


async def test_recipes_validation_errors(client: httpx.AsyncClient) -> None:
    assert (await client.post("/api/recipes", json={"ingredients": []})).status_code == 422
    assert (await client.post("/api/recipes", json={"ingredients": ["a"] * 41})).status_code == 422
    bad_diet = {"ingredients": ["huevo"], "prefs": {"diet": "carnívora"}}
    assert (await client.post("/api/recipes", json=bad_diet)).status_code == 422


async def test_recipes_retries_once_on_bad_json(make_client: Factory) -> None:
    s = make_settings()
    flaky = FlakyClient(s)
    client = await make_client(llm=flaky)
    r = await client.post("/api/recipes", json={"ingredients": ["huevo", "tomate"]})
    assert r.status_code == 200
    assert flaky.calls == 2
    assert r.json()["metrics"]["attempts"] == 2


async def test_llm_down_returns_503_with_demo(make_client: Factory) -> None:
    client = await make_client(llm=DownClient(make_settings()))
    r = await client.post("/api/analyze", **upload())
    assert r.status_code == 503
    assert r.json()["demo_available"] is True
    r = await client.post("/api/recipes", json={"ingredients": ["huevo"]})
    assert r.status_code == 503 and r.json()["demo_available"] is True
    health = (await client.get("/api/health")).json()
    assert health["status"] == "ok" and health["llm"]["status"] == "down"


async def test_demo_endpoint(client: httpx.AsyncClient) -> None:
    r = await client.get("/api/demo")
    assert r.status_code == 200
    body = r.json()
    assert body["ingredients"] and len(body["recipes"]["recipes"]) == 3


async def test_rate_limit_per_ip(make_client: Factory) -> None:
    client = await make_client(rate_limit_per_hour=2)
    a = {"X-Forwarded-For": "203.0.113.7"}
    b = {"X-Forwarded-For": "198.51.100.9"}
    body = {"ingredients": ["huevo"]}
    assert (await client.post("/api/recipes", json=body, headers=a)).status_code == 200
    assert (await client.post("/api/recipes", json=body, headers=a)).status_code == 200
    r = await client.post("/api/recipes", json=body, headers=a)
    assert r.status_code == 429
    assert int(r.headers["retry-after"]) > 0
    assert (await client.post("/api/recipes", json=body, headers=b)).status_code == 200


async def test_rate_limit_uses_rightmost_trusted_ip(make_client: Factory) -> None:
    client = await make_client(rate_limit_per_hour=1)
    body = {"ingredients": ["huevo"]}
    # The client spoofs the leftmost entry; the proxy appends the real IP.
    h1 = {"X-Forwarded-For": "1.1.1.1, 203.0.113.7"}
    h2 = {"X-Forwarded-For": "2.2.2.2, 203.0.113.7"}
    assert (await client.post("/api/recipes", json=body, headers=h1)).status_code == 200
    assert (await client.post("/api/recipes", json=body, headers=h2)).status_code == 429


async def test_queue_full_returns_429_with_position(make_client: Factory) -> None:
    s = make_settings(max_concurrent=1, max_queue=1)
    slow = SlowClient(s)
    client = await make_client(llm=slow, max_concurrent=1, max_queue=1)
    first = asyncio.create_task(client.post("/api/analyze", **upload()))
    await asyncio.sleep(0.05)
    second = asyncio.create_task(client.post("/api/analyze", **upload()))
    await asyncio.sleep(0.05)
    q = (await client.get("/api/queue")).json()
    assert q["active"] == 1 and q["waiting"] == 1
    third = await client.post("/api/analyze", **upload())
    assert third.status_code == 429
    assert third.json()["queue_position"] == 2
    slow.release.set()
    assert (await first).status_code == 200
    assert (await second).status_code == 200


async def test_cors_only_allowed_origins(client: httpx.AsyncClient) -> None:
    ok = await client.options(
        "/api/recipes", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"}
    )
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    bad = await client.options(
        "/api/recipes", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"}
    )
    assert "access-control-allow-origin" not in bad.headers


async def test_evals_endpoint(make_client: Factory, tmp_path: Any) -> None:
    client = await make_client(evals_dir=tmp_path)
    assert (await client.get("/api/evals")).status_code == 404
    (tmp_path / "m-2026.json").write_text('{"model": "m", "vision": {"f1": 0.8}}')
    r = await client.get("/api/evals")
    assert r.status_code == 200 and r.json()["latest"]["model"] == "m"


async def test_evals_keeps_latest_run_per_dataset(make_client: Factory, tmp_path: Any) -> None:
    def run(name: str, date: str, dataset: str, f1: float) -> None:
        body = {"date": date, "mode": "ollama", "vision_model": "m", "dataset": dataset, "vision": {"f1": f1}}
        (tmp_path / f"{name}.json").write_text(json.dumps(body))

    run("a", "2026-01-01", "synthetic", 0.5)
    run("b", "2026-01-03", "synthetic", 0.6)
    run("c", "2026-01-02", "openimages", 0.7)
    client = await make_client(evals_dir=tmp_path)
    runs = (await client.get("/api/evals")).json()["runs"]
    assert [(r["dataset"], r["vision"]["f1"]) for r in runs] == [("openimages", 0.7), ("synthetic", 0.6)]
