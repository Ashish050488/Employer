"""Stale-while-revalidate holder for an immutable snapshot rebuilt from disk in a worker thread."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from typing import Generic, TypeVar

SnapshotType = TypeVar("SnapshotType")
logger = logging.getLogger("harbor_pipeline.service.snapshot")


class SnapshotRefresher(Generic[SnapshotType]):
    """Serve the current snapshot; rebuild it in the background at most once per interval.

    ``rebuild`` receives the previous snapshot (or None) and returns the new one; it runs in a
    thread so disk I/O never blocks the event loop. Concurrent callers share one rebuild.
    """

    def __init__(
        self,
        name: str,
        interval_seconds: float,
        rebuild: Callable[[SnapshotType | None], SnapshotType],
    ) -> None:
        self.name = name
        self.interval_seconds = interval_seconds
        self._rebuild = rebuild
        self._snapshot: SnapshotType | None = None
        self._checked_at = float("-inf")
        self._refresh_task: asyncio.Task[None] | None = None

    async def get(self) -> SnapshotType:
        is_stale = time.monotonic() - self._checked_at >= self.interval_seconds
        if is_stale and self._refresh_task is None:
            self._refresh_task = asyncio.create_task(self._refresh())
        must_wait = self._snapshot is None or (is_stale and self.interval_seconds == 0)
        if must_wait and self._refresh_task is not None:
            await asyncio.shield(self._refresh_task)
        if self._snapshot is None:
            raise RuntimeError(f"{self.name} snapshot could not be loaded")
        return self._snapshot

    async def refresh_now(self) -> SnapshotType:
        """Force a rebuild (used after a run finishes so new tasks appear immediately)."""
        if self._refresh_task is not None:
            await asyncio.shield(self._refresh_task)
        self._checked_at = float("-inf")
        return await self.get()

    async def _refresh(self) -> None:
        try:
            self._snapshot = await asyncio.to_thread(self._rebuild, self._snapshot)
        except Exception:
            logger.exception("snapshot rebuild failed", extra={"snapshot": self.name})
        finally:
            self._checked_at = time.monotonic()
            self._refresh_task = None
