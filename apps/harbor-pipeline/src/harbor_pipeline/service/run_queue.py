"""Bounded FIFO of queued run ids drained by a fixed pool of worker tasks."""

from __future__ import annotations

import asyncio
import logging
from collections import deque
from collections.abc import Awaitable, Callable

logger = logging.getLogger("harbor_pipeline.service.queue")


class RunQueue:
    """Admission is bounded by ``maximum_length``; ``worker_concurrency`` runs execute at once.

    A deque (rather than ``asyncio.Queue``) lets cancelled runs leave the middle of the queue and
    lets restart recovery re-enqueue runs that were admitted before the restart.
    """

    def __init__(
        self, maximum_length: int, worker_concurrency: int, execute_run: Callable[[str], Awaitable[None]]
    ) -> None:
        self.maximum_length = maximum_length
        self.worker_concurrency = worker_concurrency
        self._execute_run = execute_run
        self._pending_run_ids: deque[str] = deque()
        self._condition = asyncio.Condition()
        self._worker_tasks: list[asyncio.Task[None]] = []
        self._executing_run_ids: set[str] = set()
        self._is_stopping = False

    @property
    def depth(self) -> int:
        return len(self._pending_run_ids)

    @property
    def executing_count(self) -> int:
        return len(self._executing_run_ids)

    def has_capacity(self) -> bool:
        return len(self._pending_run_ids) < self.maximum_length

    def position_of(self, run_id: str) -> int | None:
        try:
            return self._pending_run_ids.index(run_id) + 1
        except ValueError:
            return None

    async def enqueue(self, run_id: str) -> None:
        """Append a run. Callers check ``has_capacity`` first (restart recovery may exceed it)."""
        async with self._condition:
            self._pending_run_ids.append(run_id)
            self._condition.notify()

    async def remove(self, run_id: str) -> bool:
        async with self._condition:
            try:
                self._pending_run_ids.remove(run_id)
            except ValueError:
                return False
            return True

    def start(self) -> None:
        self._is_stopping = False
        self._worker_tasks = [
            asyncio.create_task(self._work(worker_index), name=f"run-worker-{worker_index}")
            for worker_index in range(self.worker_concurrency)
        ]

    async def stop(self) -> None:
        """Stop workers; a worker in the middle of a run is cancelled (which terminates its subprocess)."""
        self._is_stopping = True
        async with self._condition:
            self._condition.notify_all()
        for worker_task in self._worker_tasks:
            worker_task.cancel()
        await asyncio.gather(*self._worker_tasks, return_exceptions=True)
        self._worker_tasks = []

    async def _work(self, worker_index: int) -> None:
        while not self._is_stopping:
            async with self._condition:
                await self._condition.wait_for(lambda: self._pending_run_ids or self._is_stopping)
                if self._is_stopping:
                    return
                run_id = self._pending_run_ids.popleft()
                self._executing_run_ids.add(run_id)
            try:
                await self._execute_run(run_id)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("run worker crashed", extra={"runId": run_id, "workerIndex": worker_index})
            finally:
                self._executing_run_ids.discard(run_id)
