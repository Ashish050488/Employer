"""Task catalog endpoints: list, detail, raw files (ETag) and zip archive."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request
from fastapi.responses import Response, StreamingResponse

from ..api_schemas import Envelope, FileKind, TaskDetail, TaskSummary
from ..cached_json_response import build_cached_json_response
from ..envelope import ApiError
from ..service_container import get_container
from ..task_files import TaskFileNotFoundError, is_entity_tag_matched, iterate_task_archive

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])

TaskSlugPath = Annotated[str, Path(alias="taskSlug", pattern=r"^[a-z0-9][a-z0-9._-]{0,127}$")]
DEFAULT_PAGE_SIZE = 20
MAXIMUM_PAGE_SIZE = 100


@router.get("", response_model=Envelope[list[TaskSummary]])
async def list_tasks(
    request: Request,
    cursor: Annotated[str | None, Query(max_length=1024)] = None,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=MAXIMUM_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    category: Annotated[str | None, Query(max_length=64)] = None,
    search: Annotated[str | None, Query(max_length=200)] = None,
) -> Response:
    container = get_container(request)
    task_queries = container.task_queries
    cache_key = ("tasks", cursor, page_size, category, search, await task_queries.get_data_version())

    async def build_envelope() -> dict:
        task_summaries, page_meta = await task_queries.list_task_summaries(
            cursor=cursor, page_size=page_size, category=category, search=search
        )
        return {"data": task_summaries, "meta": page_meta, "error": None}

    cached_body = await container.response_cache.get_or_build(cache_key, build_envelope)
    return build_cached_json_response(request, cached_body)


@router.get("/{taskSlug}", response_model=Envelope[TaskDetail])
async def get_task(request: Request, task_slug: TaskSlugPath) -> Response:
    container = get_container(request)
    task_queries = container.task_queries
    cache_key = ("task", task_slug, await task_queries.get_data_version())

    async def build_envelope() -> dict:
        return {"data": await task_queries.get_task_detail(task_slug), "meta": {}, "error": None}

    cached_body = await container.response_cache.get_or_build(cache_key, build_envelope)
    return build_cached_json_response(request, cached_body)


@router.get(
    "/{taskSlug}/files/{fileKind}",
    response_class=Response,
    responses={200: {"content": {"text/plain": {}}}, 304: {"description": "Not modified (If-None-Match)"}},
)
async def get_task_file(
    request: Request,
    task_slug: TaskSlugPath,
    file_kind: Annotated[FileKind, Path(alias="fileKind")],
) -> Response:
    container = get_container(request)
    record = await container.task_queries.get_task_record(task_slug)
    try:
        file_content = await container.file_cache.load(record, file_kind)
    except TaskFileNotFoundError:
        raise ApiError(404, "TASK_FILE_NOT_FOUND", f"Task '{task_slug}' has no {file_kind} file.") from None
    cache_headers = {
        "ETag": file_content.entity_tag,
        "Cache-Control": f"public, max-age={container.settings.file_cache_maximum_age_seconds}, must-revalidate",
    }
    if is_entity_tag_matched(request.headers.get("if-none-match"), file_content.entity_tag):
        return Response(status_code=304, headers=cache_headers)
    return Response(file_content.content, media_type=file_content.media_type, headers=cache_headers)


@router.get(
    "/{taskSlug}/archive",
    response_class=StreamingResponse,
    responses={200: {"content": {"application/zip": {}}}},
)
async def download_task_archive(request: Request, task_slug: TaskSlugPath) -> StreamingResponse:
    record = await get_container(request).task_queries.get_task_record(task_slug)
    return StreamingResponse(
        iterate_task_archive(record.directory, record.slug),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{record.slug}.zip"',
            "Cache-Control": "no-cache",
        },
    )
