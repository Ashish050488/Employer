"""Locust scenario for the task factory service.

User mix (by weight, matching the expected production traffic):
  60% TaskBrowsingUser     paginated + filtered task list
  20% TaskDetailUser       task detail, then files with ETag revalidation (If-None-Match -> 304)
  10% MonitoringUser       evidence summary and health
   8% RunStreamWatcherUser holds an SSE stream on a run for 30-60 s
   2% RunSubmitterUser     POST /runs; 202, 409 and 429 are correct backpressure, counted as success

Environment: FACTORY_API_TOKEN (bearer token for POST /runs).
"""

from __future__ import annotations

import os
import random
import time

from locust import HttpUser, between, task
from locust.contrib.fasthttp import FastHttpUser

API_PREFIX = "/api/v1"
CATEGORIES = ["types", "parsing", "routing", "environment", "termui", "formatting", "missing-category"]
SEARCH_TERMS = ["click", "option", "duration", "prompt", "alias", "env", "zzz-no-match"]
PAGE_SIZES = [10, 20, 50]
FILE_KINDS = ["solution-patch", "feature-tests", "task-toml", "dockerfile", "instruction"]
RUN_REQUEST_BODIES = [
    {"kind": "generate", "count": 1}, {"kind": "generate", "count": 2}, {"kind": "generate", "count": 3},
    {"kind": "validate", "repeat": 1}, {"kind": "validate", "repeat": 2}, {"kind": "mutate"},
    {"kind": "run-all", "count": 1, "repeat": 1},
]
ACCEPTED_RUN_STATUS_CODES = {202, 409, 429}
AUTHORIZATION_HEADERS = {"Authorization": f"Bearer {os.environ.get('FACTORY_API_TOKEN', '')}"}
known_task_slugs: list[str] = []


def remember_task_slugs(response_json: dict) -> None:
    for task_summary in response_json.get("data") or []:
        if len(known_task_slugs) < 2000 and task_summary["slug"] not in known_task_slugs:
            known_task_slugs.append(task_summary["slug"])


class TaskBrowsingUser(FastHttpUser):
    weight = 60
    wait_time = between(1, 3)

    @task
    def browse_task_list(self) -> None:
        parameters = {"pageSize": random.choice(PAGE_SIZES)}
        if random.random() < 0.4:
            parameters["category"] = random.choice(CATEGORIES)
        if random.random() < 0.25:
            parameters["search"] = random.choice(SEARCH_TERMS)
        for _page_number in range(random.choice([1, 1, 2, 3])):
            with self.client.get(f"{API_PREFIX}/tasks", params=parameters, name="GET /tasks (list)",
                                 catch_response=True) as response:
                if response.status_code != 200:
                    response.failure(f"status {response.status_code}")
                    return
                body = response.json()
                remember_task_slugs(body)
                next_cursor = body["meta"]["nextCursor"]
            if not next_cursor:
                return
            parameters["cursor"] = next_cursor


class TaskDetailUser(FastHttpUser):
    weight = 20
    wait_time = between(1, 3)

    def on_start(self) -> None:
        self.entity_tags_by_url: dict[str, str] = {}
        if not known_task_slugs:
            response = self.client.get(f"{API_PREFIX}/tasks?pageSize=100", name="GET /tasks (list)")
            if response.status_code == 200:
                remember_task_slugs(response.json())

    @task
    def open_task_and_files(self) -> None:
        if not known_task_slugs:
            return
        slug = random.choice(known_task_slugs)
        self.client.get(f"{API_PREFIX}/tasks/{slug}", name="GET /tasks/[slug]")
        for file_kind in random.sample(FILE_KINDS, k=random.randint(1, 3)):
            url = f"{API_PREFIX}/tasks/{slug}/files/{file_kind}"
            headers = {"If-None-Match": self.entity_tags_by_url[url]} if url in self.entity_tags_by_url else {}
            with self.client.get(url, headers=headers, name="GET /tasks/[slug]/files/[kind]",
                                 catch_response=True) as response:
                if response.status_code in (200, 304):
                    if response.headers.get("etag"):
                        self.entity_tags_by_url[url] = response.headers["etag"]
                    response.success()
                else:
                    response.failure(f"status {response.status_code}")


class MonitoringUser(FastHttpUser):
    weight = 10
    wait_time = between(1, 3)

    @task(3)
    def read_evidence_summary(self) -> None:
        self.client.get(f"{API_PREFIX}/evidence/summary", name="GET /evidence/summary")

    @task(2)
    def read_health(self) -> None:
        self.client.get(f"{API_PREFIX}/health", name="GET /health")

    @task(1)
    def list_runs(self) -> None:
        self.client.get(f"{API_PREFIX}/runs?pageSize=20", name="GET /runs (list)")


class RunStreamWatcherUser(HttpUser):
    """Uses the requests-based client because it supports long-lived streamed bodies."""

    weight = 8
    wait_time = between(1, 2)

    @task
    def watch_run_events(self) -> None:
        runs_response = self.client.get(f"{API_PREFIX}/runs?pageSize=20", name="GET /runs (list)")
        if runs_response.status_code != 200 or not runs_response.json()["data"]:
            return
        runs = runs_response.json()["data"]
        active_runs = [run for run in runs if run["status"] in ("queued", "running")]
        run = random.choice(active_runs or runs)
        hold_seconds = random.uniform(30, 60)
        started_at = time.monotonic()
        with self.client.get(f"{API_PREFIX}/runs/{run['runId']}/events", stream=True, timeout=(10, 30),
                             name="GET /runs/[id]/events (SSE connect)", catch_response=True) as response:
            if response.status_code != 200:
                response.failure(f"status {response.status_code}")
                return
            response.success()
            try:
                for _line in response.iter_lines(chunk_size=1024):
                    if time.monotonic() - started_at >= hold_seconds:
                        break
            except Exception as stream_error:  # noqa: BLE001 - a dropped stream is reported, not raised
                self.environment.events.request.fire(
                    request_type="SSE", name="SSE stream dropped", response_time=0, response_length=0,
                    exception=stream_error, context={},
                )


class RunSubmitterUser(FastHttpUser):
    weight = 2
    wait_time = between(2, 5)

    @task
    def submit_run(self) -> None:
        with self.client.post(f"{API_PREFIX}/runs", json=random.choice(RUN_REQUEST_BODIES),
                              headers=AUTHORIZATION_HEADERS, name="POST /runs", catch_response=True) as response:
            if response.status_code in ACCEPTED_RUN_STATUS_CODES:
                response.success()
            else:
                response.failure(f"status {response.status_code}")
