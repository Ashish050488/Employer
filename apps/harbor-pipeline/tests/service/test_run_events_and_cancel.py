"""SSE replay/live/resume/heartbeat, slow-subscriber resync, and cancellation (process tree)."""

from __future__ import annotations

import asyncio
import re

import psutil
import pytest

from harbor_pipeline.service.run_event_channel import RESYNC_MARKER, RunEventChannel
from harbor_pipeline.service.run_event_log import iterate_logged_events, read_last_event_id

from .conftest import AUTHORIZATION_HEADERS, parse_server_sent_events, wait_for_run_status

pytestmark = pytest.mark.anyio


async def create_run(client, body: dict) -> str:
    response = await client.post("/api/v1/runs", json=body, headers=AUTHORIZATION_HEADERS)
    assert response.status_code == 202, response.text
    return response.json()["data"]["runId"]


async def test_events_replay_full_history_of_finished_run(client) -> None:
    run_id = await create_run(client, {"kind": "generate", "count": 1})
    await wait_for_run_status(client, run_id, {"succeeded"})
    response = await client.get(f"/api/v1/runs/{run_id}/events")
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "content-encoding" not in response.headers
    events = parse_server_sent_events(response.text)
    event_ids = [event["id"] for event in events]
    assert event_ids == list(range(1, len(events) + 1))
    assert [event["data"]["status"] for event in events if event["event"] == "status"] == [
        "queued", "running", "succeeded"]
    log_lines = [event["data"]["line"] for event in events if event["event"] == "log"]
    assert any("[fake] generate working on item 1" in line for line in log_lines)
    assert any(event["event"] == "log" and event["data"]["stream"] == "stderr" for event in events)
    assert any(event["event"] == "progress" for event in events)


async def test_events_resume_after_last_event_id(client) -> None:
    run_id = await create_run(client, {"kind": "generate", "count": 1})
    await wait_for_run_status(client, run_id, {"succeeded"})
    full_events = parse_server_sent_events((await client.get(f"/api/v1/runs/{run_id}/events")).text)
    resumed = parse_server_sent_events(
        (await client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": "5"})).text)
    assert [event["id"] for event in resumed] == [event["id"] for event in full_events if event["id"] > 5]
    by_query = parse_server_sent_events((await client.get(f"/api/v1/runs/{run_id}/events?lastEventId=7")).text)
    assert by_query[0]["id"] == 8
    invalid = await client.get(f"/api/v1/runs/{run_id}/events", headers={"Last-Event-ID": "abc"})
    assert invalid.status_code == 400 and invalid.json()["error"]["code"] == "INVALID_LAST_EVENT_ID"
    assert (await client.get("/api/v1/runs/run_" + "1" * 32 + "/events")).status_code == 404


async def test_events_stream_live_until_run_finishes_with_heartbeats(client, monkeypatch) -> None:
    # Gaps between lines (0.5 s) exceed the test heartbeat interval (0.3 s), so heartbeats must appear.
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_DELAY_SECONDS", "0.5")
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_COUNT", "3")
    run_id = await create_run(client, {"kind": "generate", "count": 3})
    stream_task = asyncio.create_task(client.get(f"/api/v1/runs/{run_id}/events"))
    await asyncio.sleep(0.2)
    health = (await client.get("/api/v1/health")).json()["data"]
    response = await asyncio.wait_for(stream_task, timeout=30)
    events = parse_server_sent_events(response.text)
    assert health["activeEventStreams"] >= 1
    assert events[-1]["event"] == "status" and events[-1]["data"]["status"] == "succeeded"
    assert ": heartbeat" in response.text
    assert len({event["id"] for event in events}) == len(events)


async def test_slow_subscriber_is_resynced_from_log_without_blocking_producer(tmp_path) -> None:
    log_path = tmp_path / "run.jsonl"
    channel = RunEventChannel("run_test", log_path, ring_buffer_size=10, subscriber_queue_size=4)
    slow_subscription = channel.subscribe()
    for line_number in range(50):
        channel.publish("log", {"line": f"line {line_number}"})
    assert slow_subscription.has_overflowed and slow_subscription.queue.qsize() == 1
    assert slow_subscription.queue.get_nowait() is RESYNC_MARKER
    assert channel.find_recent_events_after(0) is None
    assert len(channel.find_recent_events_after(45)) == 5
    replayed_ids = [event.event_id async for event in iterate_logged_events(log_path, after_event_id=3)]
    assert replayed_ids == list(range(4, 51))
    channel.close()
    assert read_last_event_id(log_path) == 50


async def test_cancel_running_run_terminates_the_process_tree(client, monkeypatch) -> None:
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_DELAY_SECONDS", "0.5")
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_COUNT", "200")
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_SPAWN_CHILD", "1")
    run_id = await create_run(client, {"kind": "mutate"})
    await wait_for_run_status(client, run_id, {"running"})
    child_process_id = None
    for _attempt in range(100):
        log_path = client.service_container.coordinator.build_log_path(run_id)
        log_text = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
        match = re.search(r"spawned child process (\d+)", log_text)
        if match:
            child_process_id = int(match[1])
            break
        await asyncio.sleep(0.05)
    assert child_process_id and psutil.pid_exists(child_process_id)

    response = await client.post(f"/api/v1/runs/{run_id}/cancel", headers=AUTHORIZATION_HEADERS)
    assert response.status_code == 200
    cancelled = response.json()["data"]
    assert cancelled["status"] == "cancelled" and cancelled["resultSummary"]["errorCode"] == "RUN_CANCELLED"
    await asyncio.sleep(0.2)
    assert not psutil.pid_exists(child_process_id) or psutil.Process(child_process_id).status() == "zombie"
    again = await client.post(f"/api/v1/runs/{run_id}/cancel", headers=AUTHORIZATION_HEADERS)
    assert again.status_code == 409 and again.json()["error"]["code"] == "RUN_ALREADY_FINISHED"
    events = parse_server_sent_events((await client.get(f"/api/v1/runs/{run_id}/events")).text)
    assert events[-1]["data"]["status"] == "cancelled"


async def test_cancel_queued_run_and_cancel_requires_auth(client, monkeypatch) -> None:
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_DELAY_SECONDS", "0.3")
    blocking_run_id = await create_run(client, {"kind": "generate", "count": 1})
    queued_run_id = await create_run(client, {"kind": "generate", "count": 2})
    assert (await client.post(f"/api/v1/runs/{queued_run_id}/cancel")).status_code == 401
    response = await client.post(f"/api/v1/runs/{queued_run_id}/cancel", headers=AUTHORIZATION_HEADERS)
    assert response.status_code == 200 and response.json()["data"]["status"] == "cancelled"
    assert response.json()["data"]["startedAt"] is None
    await client.post(f"/api/v1/runs/{blocking_run_id}/cancel", headers=AUTHORIZATION_HEADERS)
