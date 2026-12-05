"""Task catalog endpoints: pagination, filters, detail, files with ETag/304, archive, invalidation."""

from __future__ import annotations

import io
import zipfile

import pytest

from .conftest import PASS_TO_PASS_COUNT, TASK_COUNT, write_task_folder

pytestmark = pytest.mark.anyio


async def test_list_tasks_paginates_with_opaque_cursor_newest_first(client) -> None:
    collected_slugs: list[str] = []
    cursor = None
    page_count = 0
    while True:
        parameters = {"pageSize": 10, **({"cursor": cursor} if cursor else {})}
        response = await client.get("/api/v1/tasks", params=parameters)
        assert response.status_code == 200
        body = response.json()
        assert body["error"] is None and body["meta"]["total"] == TASK_COUNT and body["meta"]["pageSize"] == 10
        collected_slugs += [task["slug"] for task in body["data"]]
        page_count += 1
        cursor = body["meta"]["nextCursor"]
        if cursor is None:
            break
    assert page_count == 3
    assert len(collected_slugs) == len(set(collected_slugs)) == TASK_COUNT
    assert collected_slugs[0] == "click-task-24" and collected_slugs[-1] == "click-task-00"


async def test_list_tasks_filters_by_category_and_search(client) -> None:
    by_category = (await client.get("/api/v1/tasks", params={"category": "parsing", "pageSize": 100})).json()
    assert by_category["meta"]["total"] == 8
    assert {task["category"] for task in by_category["data"]} == {"parsing"}

    by_search = (await client.get("/api/v1/tasks", params={"search": "TASK-1"})).json()
    assert by_search["meta"]["total"] == 10
    combined = (await client.get("/api/v1/tasks", params={"search": "task-1", "category": "types"})).json()
    assert all(task["category"] == "types" and "task-1" in task["slug"] for task in combined["data"])
    empty = (await client.get("/api/v1/tasks", params={"category": "missing"})).json()
    assert empty["data"] == [] and empty["meta"] == {**empty["meta"], "total": 0, "nextCursor": None}


async def test_list_tasks_rejects_bad_cursor_and_page_size(client) -> None:
    bad_cursor = await client.get("/api/v1/tasks", params={"cursor": "not-a-cursor!!"})
    assert bad_cursor.status_code == 400 and bad_cursor.json()["error"]["code"] == "INVALID_CURSOR"
    bad_page_size = await client.get("/api/v1/tasks", params={"pageSize": 0})
    assert bad_page_size.status_code == 422
    assert bad_page_size.json()["error"]["code"] == "VALIDATION_FAILED"
    assert (await client.get("/api/v1/tasks", params={"pageSize": 101})).status_code == 422


async def test_task_summary_joins_validation_and_mutation_evidence(client) -> None:
    body = (await client.get("/api/v1/tasks", params={"pageSize": 100})).json()
    tasks_by_slug = {task["slug"]: task for task in body["data"]}
    validated_task = tasks_by_slug["click-task-00"]
    assert validated_task["latestValidation"] == {
        "nopRewards": [0.0, 0.0], "oracleRewards": [1.0], "lintPassed": True,
        "executionMode": "harbor-docker", "validatedAt": "2026-12-04T15:18:01+00:00",
    }
    assert validated_task["mutationKillRate"] == 0.9
    assert validated_task["failToPassCount"] == 5 and validated_task["passToPassCount"] == PASS_TO_PASS_COUNT
    assert tasks_by_slug["click-task-01"]["latestValidation"] is None
    assert tasks_by_slug["click-task-01"]["mutationKillRate"] is None


async def test_task_detail_includes_instruction_toml_and_test_lists(client) -> None:
    response = await client.get("/api/v1/tasks/click-task-03")
    assert response.status_code == 200
    detail = response.json()["data"]
    assert detail["title"] == "Implement click-task-03"
    assert detail["instructionMarkdown"].startswith("# Implement click-task-03")
    assert detail["taskToml"]["metadata"]["category"] == "types"
    assert len(detail["failToPass"]) == 5
    assert len(detail["passToPass"]) == 50 and detail["passToPassCount"] == PASS_TO_PASS_COUNT

    missing = await client.get("/api/v1/tasks/does-not-exist")
    assert missing.status_code == 404 and missing.json()["error"]["code"] == "TASK_NOT_FOUND"
    assert (await client.get("/api/v1/tasks/..%2Fsecrets")).status_code in (404, 422)


async def test_task_files_return_etag_and_honour_if_none_match(client) -> None:
    response = await client.get("/api/v1/tasks/click-task-01/files/solution-patch")
    assert response.status_code == 200
    assert response.text == "diff --git a/click-task-01 b/click-task-01\n"
    assert response.headers["content-type"].startswith("text/plain")
    entity_tag = response.headers["etag"]
    assert entity_tag.startswith('"') and "max-age" in response.headers["cache-control"]

    revalidated = await client.get(
        "/api/v1/tasks/click-task-01/files/solution-patch", headers={"If-None-Match": entity_tag}
    )
    assert revalidated.status_code == 304 and revalidated.content == b""
    assert revalidated.headers["etag"] == entity_tag
    stale = await client.get("/api/v1/tasks/click-task-01/files/solution-patch", headers={"If-None-Match": '"x"'})
    assert stale.status_code == 200

    for file_kind in ("feature-tests", "task-toml", "dockerfile", "instruction"):
        assert (await client.get(f"/api/v1/tasks/click-task-01/files/{file_kind}")).status_code == 200
    assert (await client.get("/api/v1/tasks/click-task-01/files/secrets")).status_code == 422


async def test_task_file_etag_changes_when_file_changes(client, tasks_directory) -> None:
    first = await client.get("/api/v1/tasks/click-task-02/files/dockerfile")
    (tasks_directory / "click-task-02" / "environment" / "Dockerfile").write_bytes(b"FROM python:3.13-slim\n# new\n")
    second = await client.get("/api/v1/tasks/click-task-02/files/dockerfile")
    assert second.text == "FROM python:3.13-slim\n# new\n"
    assert second.headers["etag"] != first.headers["etag"]


async def test_task_archive_streams_a_zip_of_the_folder(client) -> None:
    response = await client.get("/api/v1/tasks/click-task-04/archive")
    assert response.status_code == 200 and response.headers["content-type"] == "application/zip"
    assert 'filename="click-task-04.zip"' in response.headers["content-disposition"]
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        names = set(archive.namelist())
        assert archive.testzip() is None
    assert {"click-task-04/task.toml", "click-task-04/solution/solution.patch",
            "click-task-04/tests/fail_to_pass.json"} <= names


async def test_catalog_picks_up_new_and_removed_task_folders(client, tasks_directory) -> None:
    write_task_folder(tasks_directory, "click-brand-new", "routing", 99_999)
    body = (await client.get("/api/v1/tasks", params={"pageSize": 1})).json()
    assert body["meta"]["total"] == TASK_COUNT + 1 and body["data"][0]["slug"] == "click-brand-new"
    (tasks_directory / "click-task-00" / "task.toml").unlink()
    after_removal = (await client.get("/api/v1/tasks")).json()
    assert after_removal["meta"]["total"] == TASK_COUNT


async def test_envelope_request_id_gzip_and_cors(client) -> None:
    response = await client.get(
        "/api/v1/tasks", params={"pageSize": 100}, headers={"Accept-Encoding": "gzip", "X-Request-ID": "abcd1234ef"}
    )
    assert response.headers["x-request-id"] == "abcd1234ef"
    assert "requestId" not in response.json()["meta"]
    assert response.headers.get("content-encoding") == "gzip"
    preflight = await client.options(
        "/api/v1/runs",
        headers={"Origin": "http://localhost:3001", "Access-Control-Request-Method": "POST",
                 "Access-Control-Request-Headers": "authorization,content-type,idempotency-key"},
    )
    assert preflight.status_code == 200
    assert preflight.headers["access-control-allow-origin"] == "http://localhost:3001"
    unknown_route = await client.get("/api/v1/nothing-here")
    assert unknown_route.status_code == 404 and unknown_route.json()["error"]["code"] == "NOT_FOUND"
    assert unknown_route.json()["meta"]["requestId"] == unknown_route.headers["x-request-id"]


async def test_list_and_detail_support_etag_revalidation(client, tasks_directory) -> None:
    first = await client.get("/api/v1/tasks", params={"pageSize": 5})
    entity_tag = first.headers["etag"]
    assert first.headers["cache-control"] == "no-cache"
    revalidated = await client.get("/api/v1/tasks", params={"pageSize": 5}, headers={"If-None-Match": entity_tag})
    assert revalidated.status_code == 304
    detail = await client.get("/api/v1/tasks/click-task-05")
    assert (await client.get("/api/v1/tasks/click-task-05",
                             headers={"If-None-Match": detail.headers["etag"]})).status_code == 304
    write_task_folder(tasks_directory, "click-newest", "types", 50_000)
    changed = await client.get("/api/v1/tasks", params={"pageSize": 5}, headers={"If-None-Match": entity_tag})
    assert changed.status_code == 200 and changed.json()["data"][0]["slug"] == "click-newest"
