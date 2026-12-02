from __future__ import annotations

import io
from collections.abc import AsyncIterator, Callable

import fakeredis
import httpx
import pytest
from PIL import Image

from app.config import Settings
from app.llm import LLMClient
from app.llm.mock import MockClient
from app.main import create_app


def make_settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "llm_mode": "mock",
        "mock_latency_ms": 0,
        "allowed_origins": "http://localhost:3000",
        "rate_limit_per_hour": 100,
        "max_upload_mb": 1,
        "redis_url": "redis://unused:6379/0",
    }
    base.update(overrides)
    return Settings(**base)  # type: ignore[arg-type]


def jpeg_bytes(size: tuple[int, int] = (1600, 1200), color: str = "orange", fmt: str = "JPEG") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, format=fmt)
    return buf.getvalue()


ClientFactory = Callable[..., "httpx.AsyncClient"]


@pytest.fixture
async def make_client() -> AsyncIterator[Callable[..., object]]:
    created: list[tuple[httpx.AsyncClient, object]] = []

    async def factory(llm: LLMClient | None = None, **overrides: object) -> httpx.AsyncClient:
        s = make_settings(**overrides)
        redis = fakeredis.FakeAsyncRedis(decode_responses=True)
        app = create_app(s, llm=llm or MockClient(s), redis=redis)
        ctx = app.router.lifespan_context(app)
        await ctx.__aenter__()
        client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
        created.append((client, ctx))
        return client

    yield factory
    for client, ctx in created:
        await client.aclose()
        await ctx.__aexit__(None, None, None)  # type: ignore[attr-defined]


@pytest.fixture
async def client(make_client: Callable[..., object]) -> httpx.AsyncClient:
    return await make_client()  # type: ignore[no-any-return,misc]
