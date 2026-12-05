"""Dependencies that guard mutating endpoints: bearer-token auth and per-client rate limiting."""

from __future__ import annotations

import hmac
import math

from fastapi import Request

from ..envelope import ApiError
from ..service_container import get_container


def get_client_address(request: Request) -> str:
    return request.client.host if request.client else "unknown"


async def require_api_token(request: Request) -> None:
    """Require ``Authorization: Bearer <FACTORY_API_TOKEN>``; open when the token is unset (dev)."""
    expected_token = get_container(request).settings.api_token
    if not expected_token:
        return
    scheme, _separator, presented_token = request.headers.get("authorization", "").partition(" ")
    is_token_valid = scheme.lower() == "bearer" and hmac.compare_digest(
        presented_token.strip().encode("utf-8"), expected_token.encode("utf-8")
    )
    if not is_token_valid:
        raise ApiError(
            401,
            "UNAUTHORIZED",
            "A valid bearer token is required.",
            headers={"WWW-Authenticate": 'Bearer realm="task-factory"'},
        )


async def limit_run_creation_rate(request: Request) -> None:
    retry_after_seconds = get_container(request).run_rate_limiter.try_acquire(get_client_address(request))
    if retry_after_seconds > 0:
        raise ApiError(
            429,
            "RATE_LIMITED",
            "Too many run submissions from this client. Retry later.",
            headers={"Retry-After": str(max(1, math.ceil(retry_after_seconds)))},
        )
