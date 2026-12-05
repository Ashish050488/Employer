"""One-producer / many-subscriber event fan-out for a single run.

Every event is appended to the run's JSONL log *before* it is offered to subscribers, so the log
is always a superset of what any subscriber has seen. Each subscriber owns a bounded queue; when a
slow subscriber's queue fills up, its queue is cleared and replaced by a RESYNC marker, and the
subscriber catches up from the log file. The producer never waits on a subscriber.
"""

from __future__ import annotations

import asyncio
import json
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

from .run_models import utc_now_iso


@dataclass(frozen=True, slots=True)
class RunEvent:
    event_id: int
    event_name: str
    payload: dict[str, Any]

    def to_json_line(self) -> str:
        return json.dumps({"id": self.event_id, "event": self.event_name, "data": self.payload}) + "\n"


RESYNC_MARKER = object()
CLOSE_MARKER = object()


class EventSubscription:
    def __init__(self, maximum_queue_size: int) -> None:
        self.queue: asyncio.Queue[object] = asyncio.Queue(maxsize=max(2, maximum_queue_size))
        self.has_overflowed = False
        self.overflow_count = 0

    def offer(self, event: RunEvent) -> None:
        if self.has_overflowed:
            return
        try:
            self.queue.put_nowait(event)
        except asyncio.QueueFull:
            self.has_overflowed = True
            self.overflow_count += 1
            self._replace_queue_with(RESYNC_MARKER)

    def rearm(self) -> None:
        """Called by the consumer right before it replays the log after a RESYNC."""
        self.has_overflowed = False

    def close(self) -> None:
        if self.has_overflowed or self.queue.full():
            self._replace_queue_with(RESYNC_MARKER, CLOSE_MARKER)
            return
        self.queue.put_nowait(CLOSE_MARKER)

    def _replace_queue_with(self, *markers: object) -> None:
        while not self.queue.empty():
            self.queue.get_nowait()
        for marker in markers:
            self.queue.put_nowait(marker)


class RunEventChannel:
    def __init__(
        self,
        run_id: str,
        log_path: Path,
        *,
        ring_buffer_size: int,
        subscriber_queue_size: int,
        next_event_id: int = 1,
    ) -> None:
        self.run_id = run_id
        self.log_path = log_path
        self.subscriber_queue_size = subscriber_queue_size
        self.recent_events: deque[RunEvent] = deque(maxlen=ring_buffer_size)
        self.subscriptions: set[EventSubscription] = set()
        self.next_event_id = next_event_id
        self.is_closed = False
        self._log_file: IO[str] | None = None

    @property
    def last_event_id(self) -> int:
        return self.next_event_id - 1

    def publish(self, event_name: str, payload: dict[str, Any]) -> RunEvent:
        if self.is_closed:
            raise RuntimeError(f"event channel for run {self.run_id} is closed")
        event = RunEvent(self.next_event_id, event_name, {**payload, "at": utc_now_iso()})
        self.next_event_id += 1
        log_file = self._open_log_file()
        log_file.write(event.to_json_line())
        log_file.flush()
        self.recent_events.append(event)
        for subscription in tuple(self.subscriptions):
            subscription.offer(event)
        return event

    def subscribe(self) -> EventSubscription:
        subscription = EventSubscription(self.subscriber_queue_size)
        if self.is_closed:
            subscription.close()
        else:
            self.subscriptions.add(subscription)
        return subscription

    def unsubscribe(self, subscription: EventSubscription) -> None:
        self.subscriptions.discard(subscription)

    def find_recent_events_after(self, after_event_id: int) -> list[RunEvent] | None:
        """Events newer than ``after_event_id`` from memory, or None when the ring no longer covers them."""
        if after_event_id >= self.last_event_id:
            return []
        if not self.recent_events or self.recent_events[0].event_id > after_event_id + 1:
            return None
        return [event for event in self.recent_events if event.event_id > after_event_id]

    def disconnect_subscribers(self) -> None:
        """End every live stream (used at shutdown) while the run itself keeps publishing."""
        for subscription in tuple(self.subscriptions):
            subscription.close()
        self.subscriptions.clear()

    def close(self) -> None:
        if self.is_closed:
            return
        self.is_closed = True
        self.disconnect_subscribers()
        if self._log_file is not None:
            self._log_file.close()
            self._log_file = None

    def _open_log_file(self) -> IO[str]:
        if self._log_file is None:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self._log_file = open(self.log_path, "a", encoding="utf-8", newline="\n")  # noqa: SIM115
        return self._log_file
