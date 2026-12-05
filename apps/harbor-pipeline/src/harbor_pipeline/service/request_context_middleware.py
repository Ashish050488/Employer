"""Pure ASGI middleware: request ids, response timing and one structured access log line."""

from __future__ import annotations

import logging
import re
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .logging_setup import request_id_context

access_logger = logging.getLogger("harbor_pipeline.service.access")

REQUEST_ID_HEADER = b"x-request-id"
_VALID_INCOMING_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,128}$")


class RequestContextMiddleware:
    """Assign (or accept) a request id, echo it back, and log method/path/status/duration."""

    def __init__(self, application: ASGIApp, *, should_log_requests: bool = True) -> None:
        self.application = application
        self.should_log_requests = should_log_requests

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.application(scope, receive, send)
            return

        request_id = _extract_request_id(scope) or uuid.uuid4().hex
        context_token = request_id_context.set(request_id)
        started_at = time.perf_counter()
        response_status_code = 500

        async def send_with_request_id(message: Message) -> None:
            nonlocal response_status_code
            if message["type"] == "http.response.start":
                response_status_code = message["status"]
                headers = list(message.get("headers", []))
                headers.append((REQUEST_ID_HEADER, request_id.encode("ascii")))
                message["headers"] = headers
            await send(message)

        try:
            await self.application(scope, receive, send_with_request_id)
        finally:
            if self.should_log_requests:
                duration_milliseconds = round((time.perf_counter() - started_at) * 1000, 2)
                client = scope.get("client")
                access_logger.info(
                    "request completed",
                    extra={
                        "method": scope.get("method"),
                        "path": scope.get("path"),
                        "statusCode": response_status_code,
                        "durationMs": duration_milliseconds,
                        "clientAddress": client[0] if client else None,
                    },
                )
            request_id_context.reset(context_token)


def _extract_request_id(scope: Scope) -> str | None:
    for header_name, header_value in scope.get("headers", []):
        if header_name == REQUEST_ID_HEADER:
            candidate = header_value.decode("latin-1")
            return candidate if _VALID_INCOMING_REQUEST_ID.match(candidate) else None
    return None
