"""Fixtures for service tests: a synthetic task catalog, evidence files and an in-process client."""

from __future__ import annotations

import asyncio
import json
import os
import time
from collections.abc import AsyncIterator, Callable
from pathlib import Path

import httpx
import pytest

from harbor_pipeline.service.application import create_application
from harbor_pipeline.service.settings import ServiceSettings

API_TOKEN = "test-token-value"
AUTHORIZATION_HEADERS = {"Authorization": f"Bearer {API_TOKEN}"}
CATEGORIES = ("types", "parsing", "routing")
TASK_COUNT = 25
PASS_TO_PASS_COUNT = 120


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


def write_task_folder(tasks_directory: Path, slug: str, category: str, created_offset_seconds: int) -> Path:
    task_directory = tasks_directory / slug
    for subdirectory in ("environment", "solution", "tests"):
        (task_directory / subdirectory).mkdir(parents=True, exist_ok=True)
    (task_directory / "task.toml").write_text(
        f'schema_version = "1.4"\n[task]\nname = "task-factory/{slug}"\ndescription = "Description of {slug}"\n'
        f'[metadata]\nbase_commit = "abc123"\nrelease_tag = "8.5.1"\ncategory = "{category}"\n'
        f'difficulty = "medium"\ngenerator_mode = "blueprint"\ntags = ["click", "{category}"]\n',
        encoding="utf-8",
    )
    (task_directory / "instruction.md").write_text(f"# Implement {slug}\n\nDo the thing.\n", encoding="utf-8")
    (task_directory / "environment" / "Dockerfile").write_text("FROM python:3.12-slim\n", encoding="utf-8")
    (task_directory / "solution" / "solution.patch").write_text(f"diff --git a/{slug} b/{slug}\n", encoding="utf-8", newline="\n")
    (task_directory / "tests" / "test_feature_example.py").write_text("def test_example():\n    assert True\n")
    fail_to_pass = [f"tests/test_feature_example.py::test_case_{index}" for index in range(5)]
    pass_to_pass = [f"tests/test_basic.py::test_case_{index}" for index in range(PASS_TO_PASS_COUNT)]
    (task_directory / "tests" / "fail_to_pass.json").write_text(json.dumps(fail_to_pass), encoding="utf-8")
    (task_directory / "tests" / "pass_to_pass.json").write_text(json.dumps(pass_to_pass), encoding="utf-8")
    modified_at = time.time() - 10_000 + created_offset_seconds
    os.utime(task_directory / "task.toml", (modified_at, modified_at))
    return task_directory


@pytest.fixture
def tasks_directory(tmp_path: Path) -> Path:
    directory = tmp_path / "tasks"
    for index in range(TASK_COUNT):
        write_task_folder(directory, f"click-task-{index:02d}", CATEGORIES[index % len(CATEGORIES)], index)
    return directory


@pytest.fixture
def evidence_directory(tmp_path: Path) -> Path:
    directory = tmp_path / "evidence"
    directory.mkdir()
    trial = {"agent": "nop", "reward": 0.0, "mode": "harbor-docker"}
    evidence = {
        "generated_at": "2026-12-04T15:18:01+00:00", "execution_mode": "harbor-docker", "repeat_trials": 2,
        "total_tasks": 2, "distinct_categories": ["types", "parsing"], "all_lint_passed": True,
        "all_nop_zero": True, "all_oracle_one": True,
        "tasks": [
            {"slug": "click-task-00", "lint_passed": True, "nop_runs": [trial, trial],
             "oracle_runs": [{**trial, "agent": "oracle", "reward": 1.0}]},
        ],
    }
    (directory / "evidence.json").write_text(json.dumps(evidence), encoding="utf-8")
    mutation_report = {"total_mutants": 10, "total_killed": 9, "overall_kill_rate": 0.9,
                       "tasks": [{"slug": "click-task-00", "total_mutants": 10, "killed": 9, "kill_rate": 0.9}]}
    (directory / "mutation-report.json").write_text(json.dumps(mutation_report), encoding="utf-8")
    return directory


@pytest.fixture(autouse=True)
def fast_fake_pipeline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_COUNT", "6")
    monkeypatch.setenv("FACTORY_FAKE_PIPELINE_LINE_DELAY_SECONDS", "0.01")
    for variable_name in ("FACTORY_FAKE_PIPELINE_FAIL_COMMAND", "FACTORY_FAKE_PIPELINE_SPAWN_CHILD"):
        monkeypatch.delenv(variable_name, raising=False)


@pytest.fixture
def build_settings(tmp_path: Path, tasks_directory: Path, evidence_directory: Path) -> Callable[..., ServiceSettings]:
    def build(**overrides) -> ServiceSettings:
        options = {
            "api_token": API_TOKEN, "data_directory": tmp_path / "service-data", "tasks_directory": tasks_directory,
            "evidence_directory": evidence_directory, "should_use_fake_pipeline": True,
            "catalog_refresh_interval_seconds": 0, "heartbeat_interval_seconds": 0.3,
            "should_log_requests": False, "run_rate_limit_burst": 1000, "finished_channel_retention_seconds": 0,
        }
        options.update(overrides)
        return ServiceSettings(**options)

    return build


class ServiceHarness:
    def __init__(self, settings: ServiceSettings) -> None:
        self.settings = settings
        self.application = create_application(settings)
        self.container = self.application.state.container
        self._lifespan = None
        self.client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> httpx.AsyncClient:
        self._lifespan = self.application.router.lifespan_context(self.application)
        await self._lifespan.__aenter__()
        transport = httpx.ASGITransport(app=self.application, client=("10.0.0.1", 50000))
        self.client = httpx.AsyncClient(transport=transport, base_url="http://testserver")
        self.client.service_container = self.container
        return self.client

    async def __aexit__(self, *exception_info) -> None:
        await self.client.aclose()
        await self._lifespan.__aexit__(None, None, None)


@pytest.fixture
async def client(build_settings) -> AsyncIterator[httpx.AsyncClient]:
    async with ServiceHarness(build_settings()) as service_client:
        yield service_client


async def wait_for_run_status(
    service_client: httpx.AsyncClient, run_id: str, statuses: set[str], timeout_seconds: float = 20.0
) -> dict:
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        run = (await service_client.get(f"/api/v1/runs/{run_id}")).json()["data"]
        if run["status"] in statuses:
            return run
        await asyncio.sleep(0.05)
    raise AssertionError(f"run {run_id} did not reach {statuses}; last status {run['status']}")


def parse_server_sent_events(stream_text: str) -> list[dict]:
    events = []
    for block in stream_text.split("\n\n"):
        fields: dict = {}
        for line in block.split("\n"):
            if line.startswith(":") or not line:
                continue
            name, _separator, field_value = line.partition(": ")
            fields[name] = field_value
        if "event" in fields:
            events.append({"id": int(fields["id"]) if "id" in fields else None, "event": fields["event"],
                           "data": json.loads(fields["data"])})
    return events
