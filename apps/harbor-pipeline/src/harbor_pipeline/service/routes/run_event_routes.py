"""GET /api/v1/runs/{runId}/events: Server-Sent Events with history replay, live fan-out and resume."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from pathlib import Path as FilePath
from typing import Annotated

from fastapi import APIRouter, Header, Path, Query, Request
from fastapi.responses import StreamingResponse

from ..envelope import ApiError
from ..run_event_channel import CLOSE_MARKER, RESYNC_MARKER, RunEvent, RunEventChannel
from ..run_event_log import format_server_sent_event, iterate_logged_events
from ..run_models import ACTIVE_RUN_STATUSES
from ..service_container import ServiceContainer, get_container

router = APIRouter(prefix="/api/v1/runs", tags=["runs"])

CLIENT_RECONNECT_MILLISECONDS = 3000
STREAM_LIMIT_RETRY_AFTER_SECONDS = 5
SSE_HEADERS = {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no", "Connection": "keep-alive"}


@router.get(
    "/{runId}/events",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/event-stream": {}}, "description": "event: log | progress | status"}},
)
async def stream_run_events(
    request: Request,
    run_id: Annotated[str, Path(alias="runId", pattern=r"^run_[0-9a-f]{32}$")],
    last_event_id_header: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
    last_event_id_query: Annotated[int | None, Query(alias="lastEventId", ge=0)] = None,
) -> StreamingResponse:
    container = get_container(request)
    await container.coordinator.get_run(run_id)
    if container.event_streams.active_count >= container.settings.maximum_event_streams:
        raise ApiError(503, "STREAM_LIMIT_REACHED", "Too many open event streams. Retry later.",
                       headers={"Retry-After": str(STREAM_LIMIT_RETRY_AFTER_SECONDS)})
    after_event_id = _parse_last_event_id(last_event_id_header, last_event_id_query)
    return StreamingResponse(
        _generate_event_stream(container, run_id, after_event_id), media_type="text/event-stream",
        headers=SSE_HEADERS,
    )


async def _generate_event_stream(container: ServiceContainer, run_id: str, after_event_id: int) -> AsyncIterator[str]:
    coordinator = container.coordinator
    channel = coordinator.channels_by_run_id.get(run_id)
    subscription = channel.subscribe() if channel is not None and not channel.is_closed else None
    log_path = coordinator.build_log_path(run_id)
    container.event_streams.open_stream()
    last_sent_event_id = after_event_id
    has_sent_terminal_status = False
    try:
        yield f"retry: {CLIENT_RECONNECT_MILLISECONDS}\n\n"
        async for event in _replay_events(channel, log_path, last_sent_event_id):
            has_sent_terminal_status = has_sent_terminal_status or _is_terminal_status(event)
            last_sent_event_id = event.event_id
            yield format_server_sent_event(event)
        if subscription is None:
            if not has_sent_terminal_status:
                finished_run = await coordinator.get_run(run_id)
                yield f"event: status\ndata: {json.dumps(finished_run.to_summary(), separators=(',', ':'))}\n\n"
            return
        while not container.shutdown_event.is_set():
            try:
                queued_item = await asyncio.wait_for(
                    subscription.queue.get(), timeout=container.settings.heartbeat_interval_seconds
                )
            except TimeoutError:
                yield ": heartbeat\n\n"
                continue
            if queued_item is CLOSE_MARKER:
                return
            if queued_item is RESYNC_MARKER:
                subscription.rearm()
                async for event in _replay_events(channel, log_path, last_sent_event_id):
                    last_sent_event_id = event.event_id
                    yield format_server_sent_event(event)
                continue
            if isinstance(queued_item, RunEvent) and queued_item.event_id > last_sent_event_id:
                last_sent_event_id = queued_item.event_id
                yield format_server_sent_event(queued_item)
    finally:
        if subscription is not None and channel is not None:
            channel.unsubscribe(subscription)
        container.event_streams.close_stream()


async def _replay_events(
    channel: RunEventChannel | None, log_path: FilePath, after_event_id: int
) -> AsyncIterator[RunEvent]:
    """Serve from the in-memory ring when it still covers ``after_event_id``, else from the log file."""
    if channel is not None:
        recent_events = channel.find_recent_events_after(after_event_id)
        if recent_events is not None:
            for event in recent_events:
                yield event
            return
    async for event in iterate_logged_events(log_path, after_event_id):
        yield event


def _is_terminal_status(event: RunEvent) -> bool:
    return event.event_name == "status" and event.payload.get("status") not in ACTIVE_RUN_STATUSES


def _parse_last_event_id(header_value: str | None, query_value: int | None) -> int:
    if header_value is not None and header_value.strip():
        try:
            parsed_value = int(header_value.strip())
        except ValueError:
            raise ApiError(400, "INVALID_LAST_EVENT_ID", "Last-Event-ID must be a non-negative integer.") from None
        if parsed_value < 0:
            raise ApiError(400, "INVALID_LAST_EVENT_ID", "Last-Event-ID must be a non-negative integer.")
        return parsed_value
    return query_value or 0
