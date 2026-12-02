"""In-memory inference queue.

The semaphore lives in process memory, so uvicorn must run a single worker.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager


class QueueFull(Exception):
    def __init__(self, position: int, max_queue: int) -> None:
        super().__init__(f"queue full (position {position}, max {max_queue})")
        self.position = position
        self.max_queue = max_queue


class InferenceQueue:
    def __init__(self, max_concurrent: int, max_queue: int) -> None:
        self.max_concurrent = max_concurrent
        self.max_queue = max_queue
        self._sem = asyncio.Semaphore(max_concurrent)
        self.waiting = 0
        self.active = 0

    def snapshot(self) -> dict[str, int]:
        return {
            "active": self.active,
            "waiting": self.waiting,
            "max_concurrent": self.max_concurrent,
            "max_queue": self.max_queue,
        }

    @asynccontextmanager
    async def slot(self) -> AsyncIterator[int]:
        """Reserve a slot and return how many requests were ahead."""
        busy = self.active >= self.max_concurrent or self.waiting > 0
        ahead = self.waiting if busy else 0
        if busy and self.waiting >= self.max_queue:
            raise QueueFull(position=self.waiting + 1, max_queue=self.max_queue)
        self.waiting += 1
        try:
            await self._sem.acquire()
        finally:
            self.waiting -= 1
        self.active += 1
        try:
            yield ahead
        finally:
            self.active -= 1
            self._sem.release()
