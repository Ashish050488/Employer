"""Run lifecycle: admission (dedupe, idempotency, backpressure), execution, cancel, restart recovery."""

from __future__ import annotations

import asyncio
import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from .envelope import ApiError
from .run_event_channel import RunEventChannel
from .run_event_log import read_last_event_id
from .run_executor import ExecutionOutcome, RunExecution, RunExecutor
from .run_models import (
    RunRecord, RunStatus, build_step_plan, compute_parameter_fingerprint, normalize_run_parameters, utc_now_iso,
)
from .run_queue import RunQueue
from .run_store import RunStore
from .settings import ServiceSettings

logger = logging.getLogger("harbor_pipeline.service.runs")

QUEUE_FULL_RETRY_AFTER_SECONDS = 30
PROGRESS_PERSIST_INTERVAL_SECONDS = 1.0
CANCEL_WAIT_SECONDS = 10.0
RunFinishedHook = Callable[[RunRecord], Awaitable[None]]


class RunCoordinator:
    def __init__(self, settings: ServiceSettings, store: RunStore, executor: RunExecutor) -> None:
        self.settings = settings
        self.store = store
        self.executor = executor
        self.queue = RunQueue(settings.maximum_queue_length, settings.worker_concurrency, self._execute_run)
        self.active_runs_by_id: dict[str, RunRecord] = {}
        self.channels_by_run_id: dict[str, RunEventChannel] = {}
        self.finished_hooks: list[RunFinishedHook] = []
        self._executions_by_run_id: dict[str, RunExecution] = {}
        self._finished_events_by_run_id: dict[str, asyncio.Event] = {}
        self._last_persisted_at_by_run_id: dict[str, float] = {}
        self._submission_lock = asyncio.Lock()

    async def start(self) -> None:
        await self.store.open()
        await self._recover_after_restart()
        self.queue.start()

    async def stop(self) -> None:
        await self.queue.stop()
        for channel in self.channels_by_run_id.values():
            channel.close()
        await self.store.close()

    def build_log_path(self, run_id: str):
        return self.settings.run_logs_directory / f"{run_id}.jsonl"

    async def submit_run(
        self, *, kind: str, count: int | None, mode: str | None, repeat: int | None,
        idempotency_key: str | None, client_address: str | None,
    ) -> RunRecord:
        parameters = normalize_run_parameters(kind, count, mode, repeat)
        fingerprint = compute_parameter_fingerprint(kind, parameters)
        async with self._submission_lock:
            if idempotency_key:
                existing_run = await self.store.find_run_by_idempotency_key(idempotency_key)
                if existing_run is not None:
                    existing_run = self.active_runs_by_id.get(existing_run.run_id, existing_run)
                    raise ApiError(409, "IDEMPOTENCY_KEY_REUSED", "A run was already created with this "
                                   "Idempotency-Key.", data=existing_run.to_summary())
            duplicate_run = next((active_run for active_run in self.active_runs_by_id.values()
                                  if active_run.parameter_fingerprint == fingerprint), None)
            if duplicate_run is not None:
                raise ApiError(409, "DUPLICATE_RUN", "An identical run is already queued or running.",
                               data=duplicate_run.to_summary())
            if not self.queue.has_capacity():
                raise ApiError(429, "QUEUE_FULL", "The run queue is full. Retry later.",
                               headers={"Retry-After": str(QUEUE_FULL_RETRY_AFTER_SECONDS)})
            run = RunRecord(
                run_id=f"run_{uuid.uuid4().hex}", kind=kind, status=RunStatus.QUEUED, parameters=parameters,
                parameter_fingerprint=fingerprint, created_at=utc_now_iso(), idempotency_key=idempotency_key,
                client_address=client_address, total_steps=len(build_step_plan(kind, parameters)),
            )
            await self.store.insert_run(run)
            self._track_active_run(run, next_event_id=1)
            self.channels_by_run_id[run.run_id].publish("status", run.to_summary())
            await self.queue.enqueue(run.run_id)
        logger.info("run queued", extra={"runId": run.run_id, "kind": kind, "queueDepth": self.queue.depth})
        return run

    async def cancel_run(self, run_id: str) -> RunRecord:
        run = self.active_runs_by_id.get(run_id)
        if run is None:
            stored_run = await self.get_run(run_id)
            raise ApiError(409, "RUN_ALREADY_FINISHED", f"Run is already {stored_run.status}.",
                           data=stored_run.to_summary())
        if run.status == RunStatus.QUEUED and await self.queue.remove(run_id):
            await self._finish_run(run, RunStatus.CANCELLED, {"errorCode": "RUN_CANCELLED",
                                   "errorMessage": "The run was cancelled before it started."})
            return run
        await self._executions_by_run_id[run_id].request_cancel()
        finished_event = self._finished_events_by_run_id.get(run_id)
        if finished_event is not None:
            try:
                await asyncio.wait_for(finished_event.wait(), timeout=CANCEL_WAIT_SECONDS)
            except TimeoutError:
                pass
        return run

    async def get_run(self, run_id: str) -> RunRecord:
        run = self.active_runs_by_id.get(run_id) or await self.store.find_run_by_id(run_id)
        if run is None:
            raise ApiError(404, "RUN_NOT_FOUND", f"No run with id '{run_id}'.")
        return run

    def _track_active_run(self, run: RunRecord, next_event_id: int) -> None:
        self.active_runs_by_id[run.run_id] = run
        self._executions_by_run_id[run.run_id] = RunExecution(run.run_id)
        self._finished_events_by_run_id[run.run_id] = asyncio.Event()
        self.channels_by_run_id[run.run_id] = RunEventChannel(
            run.run_id, self.build_log_path(run.run_id), ring_buffer_size=self.settings.ring_buffer_size,
            subscriber_queue_size=self.settings.subscriber_queue_size, next_event_id=next_event_id,
        )

    async def _execute_run(self, run_id: str) -> None:
        run = self.active_runs_by_id.get(run_id)
        if run is None or run.status != RunStatus.QUEUED:
            return
        execution, channel = self._executions_by_run_id[run_id], self.channels_by_run_id[run_id]
        run.status, run.started_at = RunStatus.RUNNING, utc_now_iso()
        await self.store.save_run(run)
        channel.publish("status", run.to_summary())

        async def report_progress(should_persist: bool) -> None:
            channel.publish("progress", run.to_summary()["progress"])
            now = time.monotonic()
            if should_persist or now - self._last_persisted_at_by_run_id.get(run_id, 0.0) >= \
                    PROGRESS_PERSIST_INTERVAL_SECONDS:
                self._last_persisted_at_by_run_id[run_id] = now
                await self.store.save_run(run)

        try:
            outcome = await self.executor.execute(run, execution, channel, report_progress)
        except asyncio.CancelledError:
            await asyncio.shield(self._finish_run(run, RunStatus.FAILED, {"errorCode": "SERVICE_SHUTDOWN",
                                 "errorMessage": "The service shut down while this run was in progress."}))
            raise
        except Exception as execution_error:
            logger.exception("run execution error", extra={"runId": run_id})
            outcome = ExecutionOutcome(RunStatus.FAILED, {"errorCode": "EXECUTION_ERROR",
                                       "errorMessage": str(execution_error)})
        await self._finish_run(run, outcome.status, outcome.result_summary)

    async def _finish_run(self, run: RunRecord, status: str, result_summary: dict) -> None:
        run.status, run.finished_at, run.result_summary = status, utc_now_iso(), result_summary
        await self.store.save_run(run)
        channel = self.channels_by_run_id.get(run.run_id)
        if channel is not None:
            channel.publish("status", run.to_summary())
            channel.close()
            asyncio.get_running_loop().call_later(
                self.settings.finished_channel_retention_seconds, self.channels_by_run_id.pop, run.run_id, None)
        self.active_runs_by_id.pop(run.run_id, None)
        self._executions_by_run_id.pop(run.run_id, None)
        self._last_persisted_at_by_run_id.pop(run.run_id, None)
        finished_event = self._finished_events_by_run_id.pop(run.run_id, None)
        if finished_event is not None:
            finished_event.set()
        logger.info("run finished", extra={"runId": run.run_id, "status": status})
        for finished_hook in self.finished_hooks:
            asyncio.create_task(finished_hook(run))

    async def _recover_after_restart(self) -> None:
        for orphaned_run_id in await self.store.mark_orphaned_runs_failed(utc_now_iso()):
            orphaned_run = await self.store.find_run_by_id(orphaned_run_id)
            log_path = self.build_log_path(orphaned_run_id)
            last_event_id = await asyncio.to_thread(read_last_event_id, log_path)
            closing_channel = RunEventChannel(orphaned_run_id, log_path, ring_buffer_size=1,
                                              subscriber_queue_size=2, next_event_id=last_event_id + 1)
            closing_channel.publish("status", orphaned_run.to_summary())
            closing_channel.close()
            logger.warning("marked orphaned run failed", extra={"runId": orphaned_run_id})
        for queued_run in await self.store.find_runs_by_status(RunStatus.QUEUED):
            last_event_id = await asyncio.to_thread(read_last_event_id, self.build_log_path(queued_run.run_id))
            self._track_active_run(queued_run, next_event_id=last_event_id + 1)
            await self.queue.enqueue(queued_run.run_id)
            logger.info("re-enqueued run after restart", extra={"runId": queued_run.run_id})
