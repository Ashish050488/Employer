"""Cached, non-blocking Docker availability probe (``docker info`` with a timeout)."""

from __future__ import annotations

import asyncio
import logging
import shutil
import time

from .run_models import utc_now_iso

logger = logging.getLogger("harbor_pipeline.service.docker")

DOCKER_PROBE_TIMEOUT_SECONDS = 15.0


class DockerStatusMonitor:
    """Health checks read the cached value; a stale value triggers one background re-probe."""

    def __init__(self, interval_seconds: float) -> None:
        self.interval_seconds = interval_seconds
        self.is_available = False
        self.checked_at: str | None = None
        self._checked_at_monotonic = float("-inf")
        self._probe_task: asyncio.Task[None] | None = None

    def get_status(self) -> tuple[bool, str | None]:
        is_stale = time.monotonic() - self._checked_at_monotonic >= self.interval_seconds
        if is_stale and self._probe_task is None:
            self._probe_task = asyncio.create_task(self._probe())
        return self.is_available, self.checked_at

    async def stop(self) -> None:
        if self._probe_task is not None:
            self._probe_task.cancel()
            await asyncio.gather(self._probe_task, return_exceptions=True)

    async def _probe(self) -> None:
        try:
            self.is_available = await _is_docker_daemon_responding()
        except Exception:
            logger.exception("docker probe failed")
            self.is_available = False
        finally:
            self.checked_at = utc_now_iso()
            self._checked_at_monotonic = time.monotonic()
            self._probe_task = None


async def _is_docker_daemon_responding() -> bool:
    docker_executable = shutil.which("docker")
    if docker_executable is None:
        return False
    process = await asyncio.create_subprocess_exec(
        docker_executable, "info", "--format", "{{.ServerVersion}}",
        stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
    )
    try:
        return await asyncio.wait_for(process.wait(), timeout=DOCKER_PROBE_TIMEOUT_SECONDS) == 0
    except TimeoutError:
        process.kill()
        await process.wait()
        return False
