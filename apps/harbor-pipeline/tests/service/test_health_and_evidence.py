"""Health, evidence summary and OpenAPI docs."""

from __future__ import annotations

import pytest

from harbor_pipeline.service import __main__ as service_main
from harbor_pipeline.service.settings import ServiceSettings

pytestmark = pytest.mark.anyio


async def test_health_reports_queue_and_runtime_state(client) -> None:
    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    health = response.json()["data"]
    assert health["status"] == "ok"
    assert isinstance(health["dockerAvailable"], bool)
    assert health["queueDepth"] == 0 and health["activeRuns"] == 0
    assert health["pipelineMode"] == "fake"
    assert {"version", "maximumQueueLength", "workerConcurrency", "activeEventStreams"} <= health.keys()


async def test_evidence_summary_aggregates_validation_and_mutation(client) -> None:
    summary = (await client.get("/api/v1/evidence/summary")).json()["data"]
    assert summary["totalTasks"] == 2
    assert summary["distinctCategories"] == ["types", "parsing"] and summary["distinctCategoryCount"] == 2
    assert summary["allNopZero"] and summary["allOracleOne"] and summary["allLintPassed"]
    assert summary["mutationKillRate"] == 0.9
    assert summary["mutantsKilled"] == 9 and summary["mutantsTotal"] == 10
    assert summary["lastValidatedAt"] == "2026-12-04T15:18:01+00:00"
    assert summary["catalogTaskCount"] == 25


async def test_evidence_summary_without_evidence_files(build_settings, tmp_path) -> None:
    from .conftest import ServiceHarness

    empty_directory = tmp_path / "no-evidence"
    empty_directory.mkdir()
    async with ServiceHarness(build_settings(evidence_directory=empty_directory)) as service_client:
        summary = (await service_client.get("/api/v1/evidence/summary")).json()["data"]
    assert summary["totalTasks"] == 0 and summary["mutationKillRate"] is None
    assert summary["lastValidatedAt"] is None and summary["allNopZero"] is False


async def test_openapi_docs_are_served(client) -> None:
    assert (await client.get("/docs")).status_code == 200
    schema = (await client.get("/openapi.json")).json()
    assert "/api/v1/runs/{runId}/events" in schema["paths"]


async def test_responses_carry_security_headers(client) -> None:
    for path in ("/api/v1/health", "/api/v1/does-not-exist", "/docs"):
        response = await client.get(path)
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["x-frame-options"] == "DENY"
        assert response.headers["referrer-policy"] == "no-referrer"
        assert response.headers["content-security-policy"] == "frame-ancestors 'none'"
        assert "server" not in response.headers


def test_service_binds_loopback_by_default(monkeypatch) -> None:
    monkeypatch.delenv("FACTORY_HOST", raising=False)
    assert ServiceSettings().host == "127.0.0.1"


def test_server_runs_without_banner_or_proxy_headers(monkeypatch, tmp_path) -> None:
    captured_configs = []
    monkeypatch.setenv("FACTORY_DATA_DIRECTORY", str(tmp_path / "service-data"))
    monkeypatch.setattr(service_main.TaskFactoryServer, "run", lambda server: captured_configs.append(server.config))
    service_main.main()
    assert captured_configs[0].server_header is False
    assert captured_configs[0].proxy_headers is False
