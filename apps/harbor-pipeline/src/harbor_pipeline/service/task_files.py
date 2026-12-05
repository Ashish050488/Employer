"""Task file contents (bounded LRU keyed by task fingerprint, strong ETags) and streamed zip archives."""

from __future__ import annotations

import asyncio
import hashlib
import io
import zipfile
from collections import OrderedDict
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from .task_indexer import IGNORED_DIRECTORY_NAMES, TaskRecord

FILE_KIND_RELATIVE_PATHS = {
    "solution-patch": "solution/solution.patch",
    "task-toml": "task.toml",
    "dockerfile": "environment/Dockerfile",
    "instruction": "instruction.md",
}
FEATURE_TESTS_FILE_KIND = "feature-tests"
SUPPORTED_FILE_KINDS = (*FILE_KIND_RELATIVE_PATHS, FEATURE_TESTS_FILE_KIND)
FILE_KIND_MEDIA_TYPES = {"instruction": "text/markdown; charset=utf-8"}
DEFAULT_MEDIA_TYPE = "text/plain; charset=utf-8"


@dataclass(frozen=True, slots=True)
class TaskFileContent:
    content: bytes
    entity_tag: str
    media_type: str


class TaskFileNotFoundError(Exception):
    pass


class TaskFileCache:
    """LRU of rendered file bodies. Entries are keyed by the task fingerprint, so edits invalidate them."""

    def __init__(self, maximum_bytes: int) -> None:
        self.maximum_bytes = maximum_bytes
        self._cached_bytes = 0
        self._entries: OrderedDict[tuple[str, str, int], TaskFileContent] = OrderedDict()

    async def load(self, record: TaskRecord, file_kind: str) -> TaskFileContent:
        cache_key = (record.slug, file_kind, hash(record.fingerprint))
        cached_content = self._entries.get(cache_key)
        if cached_content is not None:
            self._entries.move_to_end(cache_key)
            return cached_content
        content = await asyncio.to_thread(read_task_file, record, file_kind)
        self._store(cache_key, content)
        return content

    def _store(self, cache_key: tuple[str, str, int], content: TaskFileContent) -> None:
        content_size = len(content.content)
        if content_size > self.maximum_bytes:
            return
        previous_content = self._entries.pop(cache_key, None)
        if previous_content is not None:
            self._cached_bytes -= len(previous_content.content)
        self._entries[cache_key] = content
        self._cached_bytes += content_size
        while self._cached_bytes > self.maximum_bytes and self._entries:
            _evicted_key, evicted_content = self._entries.popitem(last=False)
            self._cached_bytes -= len(evicted_content.content)


def read_task_file(record: TaskRecord, file_kind: str) -> TaskFileContent:
    """Blocking read of one file kind. Multiple feature test files are concatenated with headers."""
    if file_kind == FEATURE_TESTS_FILE_KIND:
        if not record.feature_test_files:
            raise TaskFileNotFoundError(file_kind)
        if len(record.feature_test_files) == 1:
            content = (record.directory / record.feature_test_files[0]).read_bytes()
        else:
            sections = [
                b"# ---- " + relative_name.encode("utf-8") + b" ----\n" + (record.directory / relative_name).read_bytes()
                for relative_name in record.feature_test_files
            ]
            content = b"\n".join(sections)
    else:
        try:
            content = (record.directory / FILE_KIND_RELATIVE_PATHS[file_kind]).read_bytes()
        except FileNotFoundError:
            raise TaskFileNotFoundError(file_kind) from None
    entity_tag = '"' + hashlib.sha256(content).hexdigest()[:32] + '"'
    return TaskFileContent(content, entity_tag, FILE_KIND_MEDIA_TYPES.get(file_kind, DEFAULT_MEDIA_TYPE))


def is_entity_tag_matched(if_none_match_header: str | None, entity_tag: str) -> bool:
    if not if_none_match_header:
        return False
    candidate_tags = [candidate.strip() for candidate in if_none_match_header.split(",")]
    return any(candidate == "*" or candidate.removeprefix("W/") == entity_tag for candidate in candidate_tags)


class _ChunkCollector(io.RawIOBase):
    """Unseekable sink: zipfile writes into it and the archive generator drains it."""

    def __init__(self) -> None:
        super().__init__()
        self.pending_chunks: list[bytes] = []

    def writable(self) -> bool:
        return True

    def write(self, chunk) -> int:  # type: ignore[override]
        self.pending_chunks.append(bytes(chunk))
        return len(chunk)

    def drain(self) -> bytes:
        drained_bytes = b"".join(self.pending_chunks)
        self.pending_chunks.clear()
        return drained_bytes


def iterate_task_archive(task_directory: Path, slug: str) -> Iterator[bytes]:
    """Yield a deflated zip of the task folder file by file (runs in Starlette's threadpool)."""
    collector = _ChunkCollector()
    with zipfile.ZipFile(collector, mode="w", compression=zipfile.ZIP_DEFLATED) as archive:
        for file_path in sorted(task_directory.rglob("*")):
            relative_path = file_path.relative_to(task_directory)
            if any(part in IGNORED_DIRECTORY_NAMES for part in relative_path.parts) or not file_path.is_file():
                continue
            archive.write(file_path, arcname=f"{slug}/{relative_path.as_posix()}")
            chunk = collector.drain()
            if chunk:
                yield chunk
    final_chunk = collector.drain()
    if final_chunk:
        yield final_chunk
