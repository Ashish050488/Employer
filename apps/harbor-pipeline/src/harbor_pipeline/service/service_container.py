"""Wires the long-lived service components together and owns their startup/shutdown order."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass, field

from fastapi import Request

from .cached_json_response import JsonBodyCache
from .docker_status import DockerStatusMonitor
from .evidence_reader import EvidenceSnapshot, rebuild_evidence_snapshot
from .rate_limiter import TokenBucketRateLimiter
from .run_coordinator import RunCoordinator
from .run_executor import RunExecutor
from .run_models import RunRecord, RunStatus
from .run_store import RunStore
from .settings import ServiceSettings
from .snapshot_refresher import SnapshotRefresher
from .task_catalog import CatalogIndexer, CatalogSnapshot
from .task_files import TaskFileCache
from .task_queries import TaskQueryService

logger = logging.getLogger("harbor_pipeline.service")


@dataclass
class EventStreamTracker:
    active_count: int = 0
    peak_count: int = 0

    def open_stream(self) -> None:
        self.active_count += 1
        self.peak_count = max(self.peak_count, self.active_count)

    def close_stream(self) -> None:
        self.active_count -= 1


@dataclass
class ServiceContainer:
    settings: ServiceSettings
    catalog_refresher: SnapshotRefresher[CatalogSnapshot]
    evidence_refresher: SnapshotRefresher[EvidenceSnapshot]
    task_queries: TaskQueryService
    file_cache: TaskFileCache
    coordinator: RunCoordinator
    run_rate_limiter: TokenBucketRateLimiter
    docker_monitor: DockerStatusMonitor
    response_cache: JsonBodyCache = field(default_factory=JsonBodyCache)
    event_streams: EventStreamTracker = field(default_factory=EventStreamTracker)
    shutdown_event: asyncio.Event = field(default_factory=asyncio.Event)
    started_at_monotonic: float = field(default_factory=time.monotonic)
    event_loop: asyncio.AbstractEventLoop | None = None

    async def start(self) -> None:
        self.event_loop = asyncio.get_running_loop()
        self.settings.data_directory.mkdir(parents=True, exist_ok=True)
        _write_self_ignoring_gitignore(self.settings)
        if not self.settings.api_token:
            logger.warning("FACTORY_API_TOKEN is not set: run creation and cancel are open to anyone (dev only)")
        await self.coordinator.start()
        await self.catalog_refresher.get()
        await self.evidence_refresher.get()
        self.docker_monitor.get_status()
        logger.info(
            "task factory service started",
            extra={"pipelineCommand": self.coordinator.executor.pipeline_command,
                   "workerConcurrency": self.settings.worker_concurrency,
                   "maximumQueueLength": self.settings.maximum_queue_length},
        )

    def begin_shutdown(self) -> None:
        """Called as soon as the server is asked to exit, so open SSE streams end promptly."""
        self.shutdown_event.set()
        for channel in tuple(self.coordinator.channels_by_run_id.values()):
            channel.disconnect_subscribers()

    async def stop(self) -> None:
        self.begin_shutdown()
        await self.coordinator.stop()
        await self.docker_monitor.stop()
        logger.info("task factory service stopped")


def build_service_container(settings: ServiceSettings) -> ServiceContainer:
    catalog_refresher = SnapshotRefresher(
        "task-catalog", settings.catalog_refresh_interval_seconds, CatalogIndexer(settings.tasks_directory).rebuild
    )
    evidence_refresher = SnapshotRefresher(
        "evidence", settings.catalog_refresh_interval_seconds,
        lambda previous: rebuild_evidence_snapshot(settings.evidence_directory, previous),
    )
    coordinator = RunCoordinator(settings, RunStore(settings.database_path), RunExecutor(settings))

    async def refresh_catalog_after_run(finished_run: RunRecord) -> None:
        if finished_run.status == RunStatus.SUCCEEDED:
            await catalog_refresher.refresh_now()
            await evidence_refresher.refresh_now()

    coordinator.finished_hooks.append(refresh_catalog_after_run)
    return ServiceContainer(
        settings=settings,
        catalog_refresher=catalog_refresher,
        evidence_refresher=evidence_refresher,
        task_queries=TaskQueryService(catalog_refresher, evidence_refresher),
        file_cache=TaskFileCache(settings.file_cache_maximum_bytes),
        coordinator=coordinator,
        run_rate_limiter=TokenBucketRateLimiter(
            settings.run_rate_limit_burst, settings.run_rate_limit_per_minute / 60.0
        ),
        docker_monitor=DockerStatusMonitor(settings.docker_check_interval_seconds),
    )


def get_container(request: Request) -> ServiceContainer:
    return request.app.state.container


def _write_self_ignoring_gitignore(settings: ServiceSettings) -> None:
    gitignore_path = settings.data_directory / ".gitignore"
    if not gitignore_path.exists():
        gitignore_path.write_text("# Runtime data of the task factory service; never committed.\n*\n",
                                  encoding="utf-8")
