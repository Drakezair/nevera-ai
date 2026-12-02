"""Settings loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    llm_mode: Literal["ollama", "mock"] = "ollama"
    ollama_url: str = "http://host.docker.internal:11434"
    vision_model: str = "qwen3-vl:4b-instruct"
    text_model: str = "qwen2.5:3b"
    keep_alive: str = "30m"
    request_timeout_s: float = 120.0
    health_timeout_s: float = 2.5
    temperature: float = 0.1
    # Small VLMs fall into "item, item, item..." loops on busy photos.
    vision_repeat_penalty: float = 1.1
    mock_latency_ms: int = 900

    allowed_origins: str = "http://localhost:3000"
    max_upload_mb: float = 8.0
    image_max_side: int = 768

    max_concurrent: int = Field(default=1, ge=1)
    max_queue: int = Field(default=3, ge=0)
    rate_limit_per_hour: int = Field(default=20, ge=0)  # 0 disables it
    trusted_proxy_hops: int = Field(default=1, ge=0)
    redis_url: str = "redis://redis:6379/0"

    evals_dir: Path = Path(__file__).resolve().parents[2] / "evals" / "results"
    log_level: str = "INFO"

    @field_validator("ollama_url")
    @classmethod
    def _strip_slash(cls, v: str) -> str:
        return v.rstrip("/")

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return int(self.max_upload_mb * 1024 * 1024)


@lru_cache
def get_settings() -> Settings:
    return Settings()
