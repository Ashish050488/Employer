"""Run endpoints: list, create (202), detail, cancel."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Header, Path, Query, Request
from fastapi.responses import JSONResponse

from ..api_schemas import CreateRunRequest, Envelope, RunDetail, RunStatusName, RunSummary
from ..cursor_codec import decode_cursor, encode_cursor
from ..envelope import ApiError, envelope_response
from ..run_models import RunRecord
from ..service_container import get_container
from .request_guards import get_client_address, limit_run_creation_rate, require_api_token

router = APIRouter(prefix="/api/v1/runs", tags=["runs"])

RunIdPath = Annotated[str, Path(alias="runId", pattern=r"^run_[0-9a-f]{32}$")]
DEFAULT_PAGE_SIZE = 20
MAXIMUM_PAGE_SIZE = 100


@router.get("", response_model=Envelope[list[RunSummary]])
async def list_runs(
    request: Request,
    cursor: Annotated[str | None, Query(max_length=1024)] = None,
    page_size: Annotated[int, Query(alias="pageSize", ge=1, le=MAXIMUM_PAGE_SIZE)] = DEFAULT_PAGE_SIZE,
    status: RunStatusName | None = None,
) -> JSONResponse:
    coordinator = get_container(request).coordinator
    after_key = None
    if cursor:
        created_at, run_id = decode_cursor(cursor, expected_length=2)
        if not isinstance(created_at, str) or not isinstance(run_id, str):
            raise ApiError(400, "INVALID_CURSOR", "The pagination cursor is malformed or expired.")
        after_key = (created_at, run_id)
    stored_runs, total_count = await coordinator.store.find_runs_page(
        page_size=page_size + 1, status=status, after=after_key
    )
    page_runs = [coordinator.active_runs_by_id.get(run.run_id, run) for run in stored_runs[:page_size]]
    has_more = len(stored_runs) > page_size
    next_cursor = encode_cursor([page_runs[-1].created_at, page_runs[-1].run_id]) if has_more else None
    return envelope_response(
        [run.to_summary() for run in page_runs],
        {"nextCursor": next_cursor, "pageSize": page_size, "total": total_count},
    )


@router.post(
    "",
    status_code=202,
    response_model=Envelope[RunSummary],
    dependencies=[Depends(require_api_token), Depends(limit_run_creation_rate)],
    responses={
        401: {"description": "Missing or invalid bearer token"},
        409: {"description": "DUPLICATE_RUN or IDEMPOTENCY_KEY_REUSED; data holds the existing run"},
        422: {"description": "VALIDATION_FAILED"},
        429: {"description": "RATE_LIMITED or QUEUE_FULL; see Retry-After"},
    },
)
async def create_run(
    request: Request,
    run_request: Annotated[CreateRunRequest, Body()],
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", min_length=1, max_length=200)] = None,
) -> JSONResponse:
    run = await get_container(request).coordinator.submit_run(
        kind=run_request.kind,
        count=run_request.count,
        mode=run_request.mode,
        repeat=run_request.repeat,
        idempotency_key=idempotency_key,
        client_address=get_client_address(request),
    )
    return envelope_response(
        run.to_summary(), status_code=202, headers={"Location": f"/api/v1/runs/{run.run_id}"}
    )


@router.get("/{runId}", response_model=Envelope[RunDetail])
async def get_run(request: Request, run_id: RunIdPath) -> JSONResponse:
    coordinator = get_container(request).coordinator
    run = await coordinator.get_run(run_id)
    return envelope_response(build_run_detail(request, run))


@router.post(
    "/{runId}/cancel",
    response_model=Envelope[RunDetail],
    dependencies=[Depends(require_api_token)],
    responses={409: {"description": "RUN_ALREADY_FINISHED"}},
)
async def cancel_run(request: Request, run_id: RunIdPath) -> JSONResponse:
    run = await get_container(request).coordinator.cancel_run(run_id)
    status_code = 202 if run.is_active else 200
    return envelope_response(build_run_detail(request, run), status_code=status_code)


def build_run_detail(request: Request, run: RunRecord) -> dict:
    coordinator = get_container(request).coordinator
    channel = coordinator.channels_by_run_id.get(run.run_id)
    return {
        **run.to_summary(),
        "queuePosition": coordinator.queue.position_of(run.run_id),
        "lastEventId": channel.last_event_id if channel else None,
        "eventsUrl": f"/api/v1/runs/{run.run_id}/events",
    }
