"""Run endpoints: auth, validation, backpressure (409/429), completion, failure, listing."""

from __future__ import annotations

import pytest

from .conftest import AUTHORIZATION_HEADERS, ServiceHarness, wait_for_run_status

pytestmark = pytest.mark.anyio


async def test_create_run_requires_bearer_token(client) -> None:
    missing = await client.post("/api/v1/runs", json={"kind": "generate"})
    assert missing.status_code == 401 and missing.json()["error"]["code"] == "UNAUTHORIZED"
    assert missing.headers["www-authenticate"].startswith("Bearer")
    wrong = await client.post("/api/v1/runs", json={"kind": "generate"}, headers={"Authorization": "Bearer nope"})
    assert wrong.status_code == 401
    accepted = await client.post("/api/v1/runs", json={"kind": "generate"}, headers=AUTHORIZATION_HEADERS)
    assert accepted.status_code == 202
    assert accepted.headers["location"] == f"/api/v1/runs/{accepted.json()['data']['runId']}"


async def test_create_run_without_configured_token_is_open(build_settings) -> None:
    async with ServiceHarness(build_settings(api_token=None)) as service_client:
        response = await service_client.post("/api/v1/runs", json={"kind": "mutate"})
    assert response.status_code == 202


@pytest.mark.parametrize(
    "invalid_body",
    [
        {"kind": "generate", "count": 0},
        {"kind": "generate", "count": 21},
        {"kind": "validate", "repeat": 0},
        {"kind": "validate", "repeat": 6},
        {"kind": "explode"},
        {"kind": "generate", "mode": "magic"},
        {"kind": "generate", "unexpected": True},
        {},
    ],
)
async def test_create_run_validates_input(client, invalid_body) -> None:
    response = await client.post("/api/v1/runs", json=invalid_body, headers=AUTHORIZATION_HEADERS)
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_FAILED" and body["data"] is None
    assert isinstance(body["error"]["details"], list) and body["error"]["details"]


async def test_identical_active_run_and_reused_idempotency_key_return_409(client, monkeypatch) -> None:
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_DELAY_SECONDS", "0.2")
    first = await client.post("/api/v1/runs", json={"kind": "generate", "count": 2}, headers=AUTHORIZATION_HEADERS)
    duplicate = await client.post("/api/v1/runs", json={"kind": "generate", "count": 2, "mode": "auto"},
                                  headers=AUTHORIZATION_HEADERS)
    assert duplicate.status_code == 409 and duplicate.json()["error"]["code"] == "DUPLICATE_RUN"
    assert duplicate.json()["data"]["runId"] == first.json()["data"]["runId"]

    keyed_headers = {**AUTHORIZATION_HEADERS, "Idempotency-Key": "submit-once-123"}
    keyed = await client.post("/api/v1/runs", json={"kind": "validate"}, headers=keyed_headers)
    assert keyed.status_code == 202
    replayed = await client.post("/api/v1/runs", json={"kind": "mutate"}, headers=keyed_headers)
    assert replayed.status_code == 409 and replayed.json()["error"]["code"] == "IDEMPOTENCY_KEY_REUSED"
    assert replayed.json()["data"]["runId"] == keyed.json()["data"]["runId"]
    await client.post(f"/api/v1/runs/{first.json()['data']['runId']}/cancel", headers=AUTHORIZATION_HEADERS)


async def test_full_queue_returns_429_with_retry_after(build_settings, monkeypatch) -> None:
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_DELAY_SECONDS", "0.3")
    async with ServiceHarness(build_settings(maximum_queue_length=1)) as service_client:
        running = await service_client.post("/api/v1/runs", json={"kind": "generate", "count": 1},
                                            headers=AUTHORIZATION_HEADERS)
        await wait_for_run_status(service_client, running.json()["data"]["runId"], {"running"})
        queued = await service_client.post("/api/v1/runs", json={"kind": "generate", "count": 2},
                                           headers=AUTHORIZATION_HEADERS)
        rejected = await service_client.post("/api/v1/runs", json={"kind": "generate", "count": 3},
                                             headers=AUTHORIZATION_HEADERS)
        health = (await service_client.get("/api/v1/health")).json()["data"]
        detail = (await service_client.get(f"/api/v1/runs/{queued.json()['data']['runId']}")).json()["data"]
    assert queued.status_code == 202
    assert rejected.status_code == 429 and rejected.json()["error"]["code"] == "QUEUE_FULL"
    assert int(rejected.headers["retry-after"]) > 0
    assert health["queueDepth"] == 1 and health["activeRuns"] == 1
    assert detail["queuePosition"] == 1


async def test_run_creation_is_rate_limited_per_client(build_settings) -> None:
    async with ServiceHarness(build_settings(run_rate_limit_burst=2, run_rate_limit_per_minute=1)) as service_client:
        statuses = [
            (await service_client.post("/api/v1/runs", json={"kind": "generate", "count": count},
                                       headers=AUTHORIZATION_HEADERS)).status_code
            for count in (1, 2, 3)
        ]
        limited = await service_client.post("/api/v1/runs", json={"kind": "mutate"}, headers=AUTHORIZATION_HEADERS)
    assert statuses == [202, 202, 429]
    assert limited.json()["error"]["code"] == "RATE_LIMITED" and int(limited.headers["retry-after"]) >= 1


async def test_run_succeeds_and_reports_progress_and_output(client) -> None:
    created = await client.post("/api/v1/runs", json={"kind": "generate", "count": 2}, headers=AUTHORIZATION_HEADERS)
    run = await wait_for_run_status(client, created.json()["data"]["runId"], {"succeeded", "failed"})
    assert run["status"] == "succeeded"
    assert run["progress"]["completedSteps"] == run["progress"]["totalSteps"] > 0
    assert run["durationMs"] is not None and run["startedAt"] and run["finishedAt"]
    assert run["resultSummary"]["exitCode"] == 0
    assert [task["slug"] for task in run["resultSummary"]["output"]] == ["fake-task-1", "fake-task-2"]


async def test_run_all_executes_each_stage_and_failed_step_is_reported(client, monkeypatch) -> None:
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_FAIL_COMMAND", "validate")
    created = await client.post("/api/v1/runs", json={"kind": "run-all", "count": 1, "repeat": 1},
                                headers=AUTHORIZATION_HEADERS)
    assert created.json()["data"]["progress"]["totalSteps"] == 4
    run = await wait_for_run_status(client, created.json()["data"]["runId"], {"succeeded", "failed"})
    assert run["status"] == "failed"
    assert run["resultSummary"]["failedStep"] == "validate" and run["resultSummary"]["exitCode"] == 1
    assert [step["name"] for step in run["resultSummary"]["steps"]] == ["init-base", "generate", "validate"]
    assert run["progress"]["completedSteps"] == 2


async def test_list_runs_paginates_and_filters_by_status(client) -> None:
    run_ids = []
    for count in (1, 2, 3):
        created = await client.post("/api/v1/runs", json={"kind": "generate", "count": count},
                                    headers=AUTHORIZATION_HEADERS)
        run_ids.append(created.json()["data"]["runId"])
    for run_id in run_ids:
        await wait_for_run_status(client, run_id, {"succeeded"})
    first_page = (await client.get("/api/v1/runs", params={"pageSize": 2})).json()
    assert first_page["meta"]["total"] == 3 and len(first_page["data"]) == 2
    second_page = (await client.get("/api/v1/runs", params={"pageSize": 2,
                                                            "cursor": first_page["meta"]["nextCursor"]})).json()
    assert second_page["meta"]["nextCursor"] is None
    listed_ids = [run["runId"] for run in first_page["data"] + second_page["data"]]
    assert listed_ids == list(reversed(run_ids))
    succeeded = (await client.get("/api/v1/runs", params={"status": "succeeded"})).json()
    assert succeeded["meta"]["total"] == 3
    assert (await client.get("/api/v1/runs", params={"status": "queued"})).json()["meta"]["total"] == 0
    assert (await client.get("/api/v1/runs", params={"status": "bogus"})).status_code == 422
    assert (await client.get("/api/v1/runs/run_" + "0" * 32)).status_code == 404
