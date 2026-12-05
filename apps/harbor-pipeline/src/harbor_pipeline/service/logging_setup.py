"""Structured JSON logging. Log I/O happens on a background thread via a queue listener."""

from __future__ import annotations

import atexit
import json
import logging
import logging.handlers
import queue
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

request_id_context: ContextVar[str | None] = ContextVar("request_id", default=None)

_STANDARD_RECORD_ATTRIBUTES = frozenset(logging.makeLogRecord({}).__dict__) | {
    "message", "asctime", "taskName", "requestId",
}
_queue_listener: logging.handlers.QueueListener | None = None


class JsonLogFormatter(logging.Formatter):
    """Format each record as one JSON object per line."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        request_id = getattr(record, "requestId", None) or request_id_context.get()
        if request_id:
            payload["requestId"] = request_id
        for attribute_name, attribute_value in record.__dict__.items():
            if attribute_name not in _STANDARD_RECORD_ATTRIBUTES and attribute_name not in payload:
                payload[attribute_name] = attribute_value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str, ensure_ascii=False)


class _RequestIdCapturingQueueHandler(logging.handlers.QueueHandler):
    """Capture the request id on the producing task before the record crosses threads."""

    def prepare(self, record: logging.LogRecord) -> logging.LogRecord:
        if not hasattr(record, "requestId"):
            record.requestId = request_id_context.get()
        record.msg = record.getMessage()
        record.args = None
        return record


def configure_logging(level: str = "INFO") -> None:
    """Route the root, uvicorn and service loggers through one JSON stdout handler."""
    global _queue_listener
    if _queue_listener is not None:
        return
    stream_handler = logging.StreamHandler(sys.stdout)
    stream_handler.setFormatter(JsonLogFormatter())
    log_queue: queue.SimpleQueue[logging.LogRecord] = queue.SimpleQueue()
    _queue_listener = logging.handlers.QueueListener(log_queue, stream_handler, respect_handler_level=False)
    _queue_listener.start()
    atexit.register(stop_logging)

    root_logger = logging.getLogger()
    root_logger.handlers = [_RequestIdCapturingQueueHandler(log_queue)]
    root_logger.setLevel(level.upper())
    for logger_name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        named_logger = logging.getLogger(logger_name)
        named_logger.handlers = []
        named_logger.propagate = True
    logging.getLogger("uvicorn.access").disabled = True


def stop_logging() -> None:
    global _queue_listener
    if _queue_listener is not None:
        _queue_listener.stop()
        _queue_listener = None
