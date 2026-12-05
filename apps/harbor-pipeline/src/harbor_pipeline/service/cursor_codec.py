"""Opaque pagination cursors: URL-safe base64 of a JSON sort key."""

from __future__ import annotations

import base64
import binascii
import json
from typing import Any

from .envelope import ApiError

MAXIMUM_CURSOR_LENGTH = 1024


def encode_cursor(sort_key: list[Any]) -> str:
    serialized_key = json.dumps(sort_key, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(serialized_key).decode("ascii").rstrip("=")


def decode_cursor(cursor: str, expected_length: int) -> list[Any]:
    """Decode a cursor or raise a 400 ``INVALID_CURSOR`` error."""
    if len(cursor) > MAXIMUM_CURSOR_LENGTH:
        raise _invalid_cursor_error()
    padding = "=" * (-len(cursor) % 4)
    try:
        sort_key = json.loads(base64.urlsafe_b64decode(cursor + padding))
    except (binascii.Error, ValueError, UnicodeDecodeError):
        raise _invalid_cursor_error() from None
    if not isinstance(sort_key, list) or len(sort_key) != expected_length:
        raise _invalid_cursor_error()
    return sort_key


def _invalid_cursor_error() -> ApiError:
    return ApiError(400, "INVALID_CURSOR", "The pagination cursor is malformed or expired.")
