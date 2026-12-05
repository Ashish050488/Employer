"""Runs survive restarts: orphaned running runs fail, queued runs resume; shutdown stops subprocesses."""

from __future__ import annotations

import asyncio

import psutil
import pytest

from harbor_pipeline.service.run_event_channel import RunEventChannel
from harbor_pipeline.service.run_models import RunRecord, RunStatus, compute_parameter_fingerprint, utc_now_iso
from harbor_pipeline.service.run_store import RunStore

from .conftest import AUTHORIZATION_HEADERS, ServiceHarness, parse_server_sent_events, wait_for_run_status

pytestmark = pytest.mark.anyio


async def seed_run(store: RunStore, settings, run_id: str, status: str, parameters: dict) -> None:
    run = RunRecord(
        run_id=run_id, kind="generate", status=status, parameters=parameters,
        parameter_fingerprint=compute_parameter_fingerprint("generate", parameters), created_at=utc_now_iso(),
        started_at=utc_now_iso() if status == RunStatus.RUNNING else None, total_steps=1,
    )
    await store.insert_run(run)
    channel = RunEventChannel(run_id, settings.run_logs_directory / f"{run_id}.jsonl", ring_buffer_size=10,
                              subscriber_queue_size=4)
    channel.publish("status", run.to_summary())
    channel.publish("log", {"line": "half-written output", "stream": "stdout", "step": "generate"})
    channel.close()


async def test_restart_marks_orphaned_runs_failed_and_resumes_queued_runs(build_settings) -> None:
    settings = build_settings()
    orphaned_run_id, queued_run_id = "run_" + "a" * 32, "run_" + "b" * 32
    store = RunStore(settings.database_path)
    await store.open()
    await seed_run(store, settings, orphaned_run_id, RunStatus.RUNNING, {"count": 1, "mode": "auto"})
    await seed_run(store, settings, queued_run_id, RunStatus.QUEUED, {"count": 2, "mode": "auto"})
    await store.close()

    async with ServiceHarness(settings) as service_client:
        orphaned_run = (await service_client.get(f"/api/v1/runs/{orphaned_run_id}")).json()["data"]
        resumed_run = await wait_for_run_status(service_client, queued_run_id, {"succeeded", "failed"})
        orphaned_events = parse_server_sent_events(
            (await service_client.get(f"/api/v1/runs/{orphaned_run_id}/events")).text)
        resumed_events = parse_server_sent_events(
            (await service_client.get(f"/api/v1/runs/{queued_run_id}/events")).text)
    assert orphaned_run["status"] == "failed"
    assert orphaned_run["resultSummary"]["errorCode"] == "SERVICE_RESTARTED"
    assert [event["id"] for event in orphaned_events] == [1, 2, 3]
    assert orphaned_events[-1]["data"]["status"] == "failed"
    assert resumed_run["status"] == "succeeded"
    assert [event["id"] for event in resumed_events] == list(range(1, len(resumed_events) + 1))


async def test_runs_persist_across_service_restarts(build_settings) -> None:
    settings = build_settings()
    async with ServiceHarness(settings) as service_client:
        created = await service_client.post("/api/v1/runs", json={"kind": "generate"}, headers=AUTHORIZATION_HEADERS)
        run_id = created.json()["data"]["runId"]
        await wait_for_run_status(service_client, run_id, {"succeeded"})
    async with ServiceHarness(settings) as restarted_client:
        listed = (await restarted_client.get("/api/v1/runs")).json()
    assert [run["runId"] for run in listed["data"]] == [run_id]
    assert listed["data"][0]["status"] == "succeeded"


async def test_graceful_shutdown_terminates_running_subprocess(build_settings, monkeypatch) -> None:
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_DELAY_SECONDS", "0.5")
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_COUNT", "200")
    settings = build_settings()
    harness = ServiceHarness(settings)
    async with harness as service_client:
        created = await service_client.post("/api/v1/runs", json={"kind": "mutate"}, headers=AUTHORIZATION_HEADERS)
        run_id = created.json()["data"]["runId"]
        await wait_for_run_status(service_client, run_id, {"running"})
        execution = harness.container.coordinator._executions_by_run_id[run_id]
        for _attempt in range(100):
            if execution.process is not None:
                break
            await asyncio.sleep(0.05)
        process_id = execution.process.pid
    assert not psutil.pid_exists(process_id) or psutil.Process(process_id).status() == "zombie"
    store = RunStore(settings.database_path)
    await store.open()
    stopped_run = await store.find_run_by_id(run_id)
    await store.close()
    assert stopped_run.status == RunStatus.FAILED
    assert stopped_run.result_summary["errorCode"] == "SERVICE_SHUTDOWN"
