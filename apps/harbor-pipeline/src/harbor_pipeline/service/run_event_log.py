"""Incremental readers for per-run JSONL event logs. Never loads a whole log into memory."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator
from pathlib import Path

from .run_event_channel import RunEvent

READ_BATCH_EVENT_COUNT = 500
TAIL_READ_BYTES = 64 * 1024


def _read_event_batch(
    log_path: Path, start_offset: int, after_event_id: int, maximum_events: int
) -> tuple[list[RunEvent], int, bool]:
    """Read complete lines from ``start_offset``. Returns (events, next offset, reached end of file)."""
    events: list[RunEvent] = []
    try:
        log_file = open(log_path, "rb")  # noqa: SIM115
    except FileNotFoundError:
        return events, start_offset, True
    with log_file:
        log_file.seek(start_offset)
        current_offset = start_offset
        while len(events) < maximum_events:
            raw_line = log_file.readline()
            if not raw_line or not raw_line.endswith(b"\n"):
                return events, current_offset, True
            current_offset += len(raw_line)
            event = _parse_event_line(raw_line)
            if event is not None and event.event_id > after_event_id:
                events.append(event)
    return events, current_offset, False


def _parse_event_line(raw_line: bytes) -> RunEvent | None:
    try:
        parsed_line = json.loads(raw_line)
        return RunEvent(int(parsed_line["id"]), str(parsed_line["event"]), dict(parsed_line["data"]))
    except (ValueError, KeyError, TypeError):
        return None


async def iterate_logged_events(log_path: Path, after_event_id: int) -> AsyncIterator[RunEvent]:
    """Yield logged events with id > ``after_event_id``, reading the file in batches off the loop."""
    current_offset = 0
    while True:
        events, current_offset, has_reached_end = await asyncio.to_thread(
            _read_event_batch, log_path, current_offset, after_event_id, READ_BATCH_EVENT_COUNT
        )
        for event in events:
            yield event
        if has_reached_end:
            return


def read_last_event_id(log_path: Path) -> int:
    """Highest event id in the log, reading only the file's tail (used on restart recovery)."""
    try:
        file_size = os.path.getsize(log_path)
    except OSError:
        return 0
    with open(log_path, "rb") as log_file:
        log_file.seek(max(0, file_size - TAIL_READ_BYTES))
        tail_lines = log_file.read().split(b"\n")
    for raw_line in reversed(tail_lines):
        event = _parse_event_line(raw_line) if raw_line.strip() else None
        if event is not None:
            return event.event_id
    return 0


def format_server_sent_event(event: RunEvent) -> str:
    data = json.dumps(event.payload, separators=(",", ":"))
    return f"id: {event.event_id}\nevent: {event.event_name}\ndata: {data}\n\n"
