"""Response envelope ``{data, meta, error}`` and the error handlers that produce it."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
import orjson
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHttpException

from .logging_setup import request_id_context

logger = logging.getLogger("harbor_pipeline.service")

HTTP_ERROR_CODES = {
    400: "BAD_REQUEST",
    401: "UNAUTHORIZED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    413: "PAYLOAD_TOO_LARGE",
    415: "UNSUPPORTED_MEDIA_TYPE",
    429: "TOO_MANY_REQUESTS",
    503: "SERVICE_UNAVAILABLE",
}


class OrjsonResponse(JSONResponse):
    """JSON response encoded with orjson (several times faster than the standard library)."""

    def render(self, content: Any) -> bytes:
        return orjson.dumps(content, option=orjson.OPT_NON_STR_KEYS)


class ApiError(Exception):
    """An expected failure that maps to an HTTP status and a stable error code."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        *,
        details: Any = None,
        headers: dict[str, str] | None = None,
        data: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers or {}
        self.data = data


def build_error_meta() -> dict[str, Any]:
    """Errors carry the request id in the body too, so it survives copy-pasted bug reports."""
    combined_meta: dict[str, Any] = {}
    request_id = request_id_context.get()
    if request_id:
        combined_meta["requestId"] = request_id
    return combined_meta


def envelope_response(
    data: Any,
    meta: dict[str, Any] | None = None,
    *,
    status_code: int = 200,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = {"data": data, "meta": dict(meta or {}), "error": None}
    return OrjsonResponse(body, status_code=status_code, headers=headers)


def error_response(
    status_code: int,
    code: str,
    message: str,
    *,
    details: Any = None,
    headers: dict[str, str] | None = None,
    data: Any = None,
) -> JSONResponse:
    error_body: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error_body["details"] = details
    body = {"data": data, "meta": build_error_meta(), "error": error_body}
    return OrjsonResponse(body, status_code=status_code, headers=headers)


def _normalize_validation_errors(validation_error: RequestValidationError) -> list[dict[str, Any]]:
    normalized_errors = []
    for error_entry in validation_error.errors():
        location = [str(part) for part in error_entry.get("loc", ()) if part not in ("body",)]
        normalized_errors.append(
            {"field": ".".join(location), "message": error_entry.get("msg", ""), "type": error_entry.get("type", "")}
        )
    return normalized_errors


def install_error_handlers(application: FastAPI) -> None:
    @application.exception_handler(ApiError)
    async def handle_api_error(_request: Request, api_error: ApiError) -> JSONResponse:
        return error_response(
            api_error.status_code,
            api_error.code,
            api_error.message,
            details=api_error.details,
            headers=api_error.headers,
            data=api_error.data,
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, validation_error: RequestValidationError) -> JSONResponse:
        return error_response(
            422,
            "VALIDATION_FAILED",
            "The request is invalid.",
            details=_normalize_validation_errors(validation_error),
        )

    @application.exception_handler(StarletteHttpException)
    async def handle_http_error(_request: Request, http_error: StarletteHttpException) -> JSONResponse:
        code = HTTP_ERROR_CODES.get(http_error.status_code, "HTTP_ERROR")
        return error_response(
            http_error.status_code, code, str(http_error.detail), headers=getattr(http_error, "headers", None)
        )

    @application.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, unexpected_error: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=unexpected_error)
        return error_response(500, "INTERNAL_ERROR", "An unexpected error occurred.")
