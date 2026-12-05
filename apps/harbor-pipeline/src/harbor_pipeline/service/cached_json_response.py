"""Serialize-once JSON responses for read-heavy endpoints.

Catalog reads are a pure function of (query, catalog snapshot, evidence snapshot), so the encoded
envelope, its gzip variant and a strong ETag are cached together. Repeated requests skip JSON
encoding and compression entirely, and clients that send If-None-Match get a 304.
"""

from __future__ import annotations

import gzip
import hashlib
from collections import OrderedDict
from collections.abc import Awaitable, Callable, Hashable
from dataclasses import dataclass
from typing import Any

import orjson
from fastapi import Request
from fastapi.responses import Response

from .task_files import is_entity_tag_matched

GZIP_COMPRESSION_LEVEL = 6
GZIP_MINIMUM_SIZE_BYTES = 1024
REVALIDATE_CACHE_CONTROL = "no-cache"


@dataclass(frozen=True, slots=True)
class CachedJsonBody:
    raw_body: bytes
    gzipped_body: bytes | None
    entity_tag: str


def encode_json_body(envelope: dict[str, Any]) -> CachedJsonBody:
    raw_body = orjson.dumps(envelope, option=orjson.OPT_NON_STR_KEYS)
    gzipped_body = (
        gzip.compress(raw_body, compresslevel=GZIP_COMPRESSION_LEVEL, mtime=0)
        if len(raw_body) >= GZIP_MINIMUM_SIZE_BYTES
        else None
    )
    entity_tag = '"' + hashlib.blake2b(raw_body, digest_size=16).hexdigest() + '"'
    return CachedJsonBody(raw_body, gzipped_body, entity_tag)


class JsonBodyCache:
    """Bounded LRU of encoded bodies. Keys must include every snapshot version the body depends on."""

    def __init__(self, maximum_entries: int = 4096) -> None:
        self.maximum_entries = maximum_entries
        self._bodies: OrderedDict[Hashable, CachedJsonBody] = OrderedDict()
        self.hit_count = 0
        self.miss_count = 0

    async def get_or_build(
        self, cache_key: Hashable, build_envelope: Callable[[], Awaitable[dict[str, Any]]]
    ) -> CachedJsonBody:
        cached_body = self._bodies.get(cache_key)
        if cached_body is not None:
            self._bodies.move_to_end(cache_key)
            self.hit_count += 1
            return cached_body
        self.miss_count += 1
        cached_body = encode_json_body(await build_envelope())
        self._bodies[cache_key] = cached_body
        if len(self._bodies) > self.maximum_entries:
            self._bodies.popitem(last=False)
        return cached_body


def build_cached_json_response(request: Request, cached_body: CachedJsonBody) -> Response:
    headers = {"ETag": cached_body.entity_tag, "Cache-Control": REVALIDATE_CACHE_CONTROL, "Vary": "Accept-Encoding"}
    if is_entity_tag_matched(request.headers.get("if-none-match"), cached_body.entity_tag):
        return Response(status_code=304, headers=headers)
    accepts_gzip = "gzip" in request.headers.get("accept-encoding", "")
    if accepts_gzip and cached_body.gzipped_body is not None:
        headers["Content-Encoding"] = "gzip"
        return Response(cached_body.gzipped_body, media_type="application/json", headers=headers)
    return Response(cached_body.raw_body, media_type="application/json", headers=headers)
