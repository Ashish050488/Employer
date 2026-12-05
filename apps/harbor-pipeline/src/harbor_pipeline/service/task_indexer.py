"""Read one task folder into an immutable ``TaskRecord`` (blocking I/O; call from a thread)."""

from __future__ import annotations

import json
import os
import re
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

PASS_TO_PASS_SAMPLE_SIZE = 50
VALID_TASK_SLUG = re.compile(r"^[a-z0-9][a-z0-9._-]{0,127}$")
FEATURE_TEST_PATTERN = re.compile(r"^test_feature_.*\.py$")
IGNORED_DIRECTORY_NAMES = frozenset({"__pycache__", ".pytest_cache", ".git"})

TaskFingerprint = tuple[tuple[str, int, int], ...]


@dataclass(frozen=True, slots=True)
class TaskRecord:
    slug: str
    directory: Path
    fingerprint: TaskFingerprint
    title: str
    description: str | None
    category: str | None
    difficulty: str | None
    generator_mode: str | None
    base_commit: str | None
    release_tag: str | None
    created_at: str
    created_at_epoch: float
    instruction_markdown: str
    task_toml: dict[str, Any]
    fail_to_pass: tuple[str, ...]
    pass_to_pass_sample: tuple[str, ...]
    pass_to_pass_count: int
    feature_test_files: tuple[str, ...]
    search_text: str = field(repr=False)

    @property
    def sort_key(self) -> tuple[float, str]:
        """Newest first, then slug ascending."""
        return (-self.created_at_epoch, self.slug)


class TaskIndexError(Exception):
    """The folder is not a readable task package."""


def compute_task_fingerprint(task_directory: Path) -> TaskFingerprint:
    """Cheap change detector: (relative path, mtime_ns, size) for every file in the task folder."""
    entries: list[tuple[str, int, int]] = []
    pending_directories = [(task_directory, "")]
    while pending_directories:
        current_directory, relative_prefix = pending_directories.pop()
        with os.scandir(current_directory) as directory_entries:
            for directory_entry in directory_entries:
                relative_name = f"{relative_prefix}{directory_entry.name}"
                if directory_entry.is_dir(follow_symlinks=False):
                    if directory_entry.name not in IGNORED_DIRECTORY_NAMES:
                        pending_directories.append((Path(directory_entry.path), f"{relative_name}/"))
                elif directory_entry.is_file(follow_symlinks=False):
                    entry_stat = directory_entry.stat(follow_symlinks=False)
                    entries.append((relative_name, entry_stat.st_mtime_ns, entry_stat.st_size))
    entries.sort()
    return tuple(entries)


def index_task_directory(task_directory: Path, fingerprint: TaskFingerprint) -> TaskRecord:
    slug = task_directory.name
    task_toml_path = task_directory / "task.toml"
    if not task_toml_path.is_file():
        raise TaskIndexError(f"{slug}: missing task.toml")
    try:
        task_toml = tomllib.loads(task_toml_path.read_text(encoding="utf-8"))
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as parse_error:
        raise TaskIndexError(f"{slug}: invalid task.toml ({parse_error})") from parse_error

    metadata = task_toml.get("metadata") or {}
    task_section = task_toml.get("task") or {}
    instruction_path = task_directory / "instruction.md"
    instruction_markdown = instruction_path.read_text(encoding="utf-8") if instruction_path.is_file() else ""
    title = _extract_title(instruction_markdown) or task_section.get("description") or slug
    fail_to_pass = _read_node_id_list(task_directory / "tests" / "fail_to_pass.json")
    pass_to_pass = _read_node_id_list(task_directory / "tests" / "pass_to_pass.json")
    created_at, created_at_epoch = _resolve_created_at(metadata, fingerprint)
    feature_test_files = tuple(
        relative_name
        for relative_name, _modified, _size in fingerprint
        if relative_name.startswith("tests/") and FEATURE_TEST_PATTERN.match(relative_name.removeprefix("tests/"))
    )
    description = task_section.get("description")
    category = _optional_string(metadata.get("category"))
    search_text = " ".join(
        part for part in (slug, title, description or "", category or "", " ".join(metadata.get("tags") or [])) if part
    ).lower()

    return TaskRecord(
        slug=slug,
        directory=task_directory,
        fingerprint=fingerprint,
        title=title,
        description=description,
        category=category,
        difficulty=_optional_string(metadata.get("difficulty")),
        generator_mode=_optional_string(metadata.get("generator_mode")),
        base_commit=_optional_string(metadata.get("base_commit")),
        release_tag=_optional_string(metadata.get("release_tag")),
        created_at=created_at,
        created_at_epoch=created_at_epoch,
        instruction_markdown=instruction_markdown,
        task_toml=task_toml,
        fail_to_pass=tuple(fail_to_pass),
        pass_to_pass_sample=tuple(pass_to_pass[:PASS_TO_PASS_SAMPLE_SIZE]),
        pass_to_pass_count=len(pass_to_pass),
        feature_test_files=feature_test_files,
        search_text=search_text,
    )


def _extract_title(instruction_markdown: str) -> str | None:
    for line in instruction_markdown.splitlines():
        stripped_line = line.strip()
        if stripped_line.startswith("# "):
            return stripped_line[2:].strip()
    return None


def _read_node_id_list(path: Path) -> list[str]:
    if not path.is_file():
        return []
    try:
        node_ids = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, UnicodeDecodeError) as parse_error:
        raise TaskIndexError(f"{path.parent.parent.name}: invalid {path.name} ({parse_error})") from parse_error
    if not isinstance(node_ids, list):
        raise TaskIndexError(f"{path.parent.parent.name}: {path.name} is not a JSON list")
    return [str(node_id) for node_id in node_ids]


def _resolve_created_at(metadata: dict[str, Any], fingerprint: TaskFingerprint) -> tuple[str, float]:
    declared_created_at = metadata.get("created_at")
    if isinstance(declared_created_at, datetime):
        moment = declared_created_at if declared_created_at.tzinfo else declared_created_at.replace(tzinfo=UTC)
        return moment.astimezone(UTC).isoformat(), moment.timestamp()
    if isinstance(declared_created_at, str):
        try:
            moment = datetime.fromisoformat(declared_created_at.replace("Z", "+00:00"))
            moment = moment if moment.tzinfo else moment.replace(tzinfo=UTC)
            return moment.astimezone(UTC).isoformat(), moment.timestamp()
        except ValueError:
            pass
    modified_nanoseconds = next(
        (modified for relative_name, modified, _size in fingerprint if relative_name == "task.toml"), 0
    )
    moment = datetime.fromtimestamp(modified_nanoseconds / 1_000_000_000, UTC)
    return moment.isoformat(), moment.timestamp()


def _optional_string(raw_value: Any) -> str | None:
    return str(raw_value) if raw_value not in (None, "") else None
