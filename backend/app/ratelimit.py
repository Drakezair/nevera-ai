"""Per-IP sliding-window rate limit backed by a Redis sorted set.

Falls back to in-memory counting when Redis is unavailable.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass

from fastapi import Request
from redis.asyncio import Redis
from redis.exceptions import RedisError

log = logging.getLogger("nevera.ratelimit")


@dataclass
class RateResult:
    allowed: bool
    remaining: int
    retry_after_s: int
    backend: str


def client_ip(request: Request, trusted_hops: int) -> str:
    """Client IP behind ``trusted_hops`` proxies.

    Proxies append to X-Forwarded-For, so only the entry at ``-trusted_hops`` is
    trustworthy; anything to its left is client-controlled.
    """
    xff = request.headers.get("x-forwarded-for")
    if xff and trusted_hops > 0:
        parts = [p.strip() for p in xff.split(",") if p.strip()]
        if parts:
            return parts[-trusted_hops] if len(parts) >= trusted_hops else parts[0]
    return request.client.host if request.client else "unknown"


class RateLimiter:
    def __init__(self, redis: Redis | None, limit_per_hour: int, window_s: int = 3600) -> None:
        self.redis = redis
        self.limit = limit_per_hour
        self.window = window_s
        self._mem: dict[str, deque[float]] = defaultdict(deque)

    async def hit(self, ip: str) -> RateResult:
        if self.limit <= 0:
            return RateResult(True, -1, 0, "off")
        now = time.time()
        if self.redis is not None:
            try:
                return await self._hit_redis(ip, now)
            except (RedisError, OSError) as e:
                log.warning("redis_unavailable_fallback_memory", extra={"error": str(e)})
        return self._hit_memory(ip, now)

    async def _hit_redis(self, ip: str, now: float) -> RateResult:
        assert self.redis is not None
        k = f"rl:{ip}"
        member = f"{now}:{uuid.uuid4().hex[:8]}"
        async with self.redis.pipeline(transaction=True) as pipe:
            pipe.zremrangebyscore(k, 0, now - self.window)
            pipe.zadd(k, {member: now})
            pipe.zcard(k)
            pipe.zrange(k, 0, 0, withscores=True)
            pipe.expire(k, self.window)
            _, _, count, oldest, _ = await pipe.execute()
        if count > self.limit:
            await self.redis.zrem(k, member)  # rejected attempts do not consume quota
            oldest_ts = oldest[0][1] if oldest else now
            retry = max(1, int(oldest_ts + self.window - now))
            return RateResult(False, 0, retry, "redis")
        return RateResult(True, self.limit - count, 0, "redis")

    def _hit_memory(self, ip: str, now: float) -> RateResult:
        q = self._mem[ip]
        while q and q[0] <= now - self.window:
            q.popleft()
        if len(q) >= self.limit:
            return RateResult(False, 0, max(1, int(q[0] + self.window - now)), "memory")
        q.append(now)
        return RateResult(True, self.limit - len(q), 0, "memory")
