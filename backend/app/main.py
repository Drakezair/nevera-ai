"""Nevera AI API."""

from __future__ import annotations

import json
import logging
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from redis.exceptions import RedisError

from app import __version__
from app.config import Settings, get_settings
from app.llm import LLMBadOutput, LLMClient, LLMUnavailable, build_client
from app.logging_setup import request_id_var, setup_logging
from app.queue import InferenceQueue, QueueFull
from app.ratelimit import RateLimiter, client_ip
from app.schemas import AnalyzeResponse, DemoResponse, RecipesRequest, RecipesResponse
from app.services.images import ALLOWED_CONTENT_TYPES, InvalidImage, prepare_image
from app.services.pipeline import analyze_image, make_recipes

log = logging.getLogger("nevera.api")
DEMO_PATH = Path(__file__).parent / "data" / "demo.json"


def create_app(settings: Settings | None = None, llm: LLMClient | None = None, redis: Redis | None = None) -> FastAPI:
    s = settings or get_settings()
    setup_logging(s.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = s
        app.state.llm = llm or build_client(s)
        app.state.redis = (
            redis
            if redis is not None
            else Redis.from_url(s.redis_url, socket_connect_timeout=1, socket_timeout=1, decode_responses=True)
        )
        app.state.queue = InferenceQueue(s.max_concurrent, s.max_queue)
        app.state.limiter = RateLimiter(app.state.redis, s.rate_limit_per_hour)
        log.info(
            "startup",
            extra={
                "llm_mode": s.llm_mode,
                "ollama_url": s.ollama_url,
                "vision_model": s.vision_model,
                "text_model": s.text_model,
                "origins": s.origins,
            },
        )
        yield
        await app.state.llm.aclose()
        if redis is None:
            await app.state.redis.aclose()

    app = FastAPI(
        title="Nevera AI API",
        version=__version__,
        description="Detects ingredients with a local vision model and suggests recipes.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=s.origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID", "Retry-After", "X-RateLimit-Remaining"],
        max_age=600,
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        rid = request.headers.get("x-request-id", "")[:64] or uuid.uuid4().hex[:12]
        token = request_id_var.set(rid)
        t0 = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            log.exception("unhandled_error", extra={"path": request.url.path})
            response = JSONResponse({"detail": "Internal server error"}, status_code=500)
        duration = int((time.perf_counter() - t0) * 1000)
        response.headers["X-Request-ID"] = rid
        if request.url.path != "/api/health" or response.status_code != 200:
            log.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.url.path,
                    "status": response.status_code,
                    "duration_ms": duration,
                    "ip": client_ip(request, s.trusted_proxy_hops),
                },
            )
        request_id_var.reset(token)
        return response

    @app.exception_handler(LLMUnavailable)
    async def _llm_down(_: Request, exc: LLMUnavailable) -> JSONResponse:
        log.warning("llm_unavailable", extra={"error": str(exc)})
        return JSONResponse(
            {
                "detail": "The model host is offline. The demo is still available.",
                "reason": str(exc),
                "demo_available": True,
            },
            status_code=503,
            headers={"Retry-After": "60"},
        )

    @app.exception_handler(LLMBadOutput)
    async def _llm_bad(_: Request, exc: LLMBadOutput) -> JSONResponse:
        log.warning("llm_bad_output", extra={"error": str(exc)})
        return JSONResponse(
            {"detail": "The model returned an invalid response. Try again.", "demo_available": True},
            status_code=502,
        )

    @app.exception_handler(QueueFull)
    async def _queue_full(_: Request, exc: QueueFull) -> JSONResponse:
        return JSONResponse(
            {
                "detail": "The model is busy. Try again in a moment.",
                "queue_position": exc.position,
                "max_queue": exc.max_queue,
            },
            status_code=429,
            headers={"Retry-After": "20"},
        )

    def get_llm(request: Request) -> LLMClient:
        return request.app.state.llm  # type: ignore[no-any-return]

    def get_queue(request: Request) -> InferenceQueue:
        return request.app.state.queue  # type: ignore[no-any-return]

    async def rate_limited(request: Request, response: Response) -> None:
        limiter: RateLimiter = request.app.state.limiter
        result = await limiter.hit(client_ip(request, s.trusted_proxy_hops))
        if not result.allowed:
            minutes = max(1, round(result.retry_after_s / 60))
            raise HTTPException(
                status_code=429,
                detail=f"Rate limit of {s.rate_limit_per_hour} analyses per hour reached. Retry in ~{minutes} min.",
                headers={"Retry-After": str(result.retry_after_s)},
            )
        if result.remaining >= 0:
            response.headers["X-RateLimit-Remaining"] = str(result.remaining)

    @app.get("/api/health")
    async def health(request: Request) -> dict[str, Any]:
        llm_state = await get_llm(request).health()
        redis_ok = False
        try:
            redis_ok = bool(await request.app.state.redis.ping())
        except (RedisError, OSError):
            redis_ok = False
        return {
            "status": "ok",
            "version": __version__,
            "llm_mode": s.llm_mode,
            "llm": llm_state,
            "models": {"vision": s.vision_model, "text": s.text_model},
            "redis": "up" if redis_ok else "down",
            "queue": get_queue(request).snapshot(),
        }

    @app.get("/api/queue")
    async def queue_state(request: Request) -> dict[str, int]:
        return get_queue(request).snapshot()

    @app.post("/api/analyze", response_model=AnalyzeResponse, dependencies=[Depends(rate_limited)])
    async def analyze(
        request: Request,
        image: UploadFile = File(..., description="JPG, PNG or WebP photo"),
    ) -> AnalyzeResponse:
        if image.content_type not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(415, f"Unsupported file type ({image.content_type}). Use JPG, PNG or WebP.")
        data = await image.read(s.max_upload_bytes + 1)
        if len(data) > s.max_upload_bytes:
            raise HTTPException(413, f"Image exceeds {s.max_upload_mb:g} MB.")
        if not data:
            raise HTTPException(400, "Empty file.")

        t0 = time.perf_counter()
        try:
            jpeg, info = prepare_image(data, s.image_max_side)
        except InvalidImage as e:
            raise HTTPException(415, str(e)) from e
        resize_ms = int((time.perf_counter() - t0) * 1000)

        t_wait = time.perf_counter()
        async with get_queue(request).slot() as ahead:
            wait_ms = int((time.perf_counter() - t_wait) * 1000)
            outcome = await analyze_image(get_llm(request), jpeg)
        timings = {"resize": resize_ms, "queue_wait": wait_ms, "inference": outcome.metrics.latency_ms}
        log.info(
            "analyze_done",
            extra={
                "timings_ms": timings,
                "image": info,
                "queue_ahead": ahead,
                "n_raw": len(outcome.raw),
                "n_clean": len(outcome.ingredients),
                "model": outcome.metrics.model,
            },
        )
        return AnalyzeResponse(
            ingredients=outcome.ingredients,
            model=outcome.metrics.model,
            latency_ms=outcome.metrics.latency_ms,
            metrics=outcome.metrics,
            timings_ms=timings,
        )

    @app.post("/api/recipes", response_model=RecipesResponse, dependencies=[Depends(rate_limited)])
    async def recipes(request: Request, body: RecipesRequest) -> RecipesResponse:
        t_wait = time.perf_counter()
        async with get_queue(request).slot() as ahead:
            wait_ms = int((time.perf_counter() - t_wait) * 1000)
            outcome = await make_recipes(get_llm(request), body.ingredients, body.prefs)
        log.info(
            "recipes_done",
            extra={
                "timings_ms": {"queue_wait": wait_ms, "inference": outcome.response.metrics.latency_ms},
                "queue_ahead": ahead,
                "kept": len(outcome.response.recipes),
            },
        )
        return outcome.response

    @app.get("/api/demo", response_model=DemoResponse)
    async def demo() -> DemoResponse:
        return DemoResponse.model_validate_json(DEMO_PATH.read_text(encoding="utf-8"))

    @app.get("/api/evals")
    async def evals() -> JSONResponse:
        d = s.evals_dir
        files = sorted(d.glob("*.json"), key=lambda p: p.stat().st_mtime) if d.is_dir() else []
        if not files:
            raise HTTPException(404, "No eval results yet. Run `make eval`.")
        runs = []
        for f in files[-6:]:
            try:
                runs.append(json.loads(f.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                continue
        latest = runs[-1] if runs else None
        return JSONResponse(
            {"latest": latest, "runs": runs},
            headers={"Cache-Control": "public, max-age=300"},
        )

    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {"name": "Nevera AI API", "docs": "/docs", "health": "/api/health"}

    return app
