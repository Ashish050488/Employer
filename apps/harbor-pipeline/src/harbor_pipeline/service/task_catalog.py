"""In-memory task catalog keyed by slug, rebuilt incrementally when task folders change."""

from __future__ import annotations

import itertools
import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from .task_indexer import (
    VALID_TASK_SLUG,
    TaskFingerprint,
    TaskIndexError,
    TaskRecord,
    compute_task_fingerprint,
    index_task_directory,
)

logger = logging.getLogger("harbor_pipeline.service.catalog")
_snapshot_sequence = itertools.count(1)


@dataclass(frozen=True)
class CatalogSnapshot:
    """Immutable view of every valid task. ``sequence`` changes whenever any task changes."""

    sequence: int
    records_by_slug: dict[str, TaskRecord] = field(default_factory=dict)
    ordered_records: tuple[TaskRecord, ...] = ()
    records_by_category: dict[str, tuple[TaskRecord, ...]] = field(default_factory=dict)
    broken_fingerprints_by_slug: dict[str, TaskFingerprint] = field(default_factory=dict)


DEFAULT_FINGERPRINT_WINDOW_SIZE = 100


class CatalogIndexer:
    """Incremental indexer. Each pass lists the tasks folder (new and removed tasks are seen at once)
    but re-fingerprints at most ``fingerprint_window_size`` existing tasks, rotating through them, so
    a pass costs O(window) directory scans instead of O(catalog).
    """

    def __init__(self, tasks_directory: Path, fingerprint_window_size: int = DEFAULT_FINGERPRINT_WINDOW_SIZE):
        self.tasks_directory = tasks_directory
        self.fingerprint_window_size = fingerprint_window_size
        self._rotation_offset = 0

    def rebuild(self, previous: CatalogSnapshot | None) -> CatalogSnapshot:
        task_directories = sorted(_list_task_directories(self.tasks_directory), key=lambda path: path.name)
        if previous is None or len(task_directories) <= self.fingerprint_window_size:
            slugs_to_check = None
        else:
            window_end = self._rotation_offset + self.fingerprint_window_size
            window = task_directories[self._rotation_offset:window_end]
            window += task_directories[: max(0, window_end - len(task_directories))]
            slugs_to_check = {path.name for path in window}
            self._rotation_offset = window_end % len(task_directories)
        return rebuild_catalog_snapshot(task_directories, previous, slugs_to_check)


def rebuild_catalog_snapshot(
    task_directories: list[Path], previous: CatalogSnapshot | None, slugs_to_check: set[str] | None = None
) -> CatalogSnapshot:
    """Re-index folders whose fingerprint changed; reuse the previous snapshot if nothing did.

    ``slugs_to_check`` limits re-fingerprinting of already-known tasks (None = check all).
    """
    previous_records = previous.records_by_slug if previous else {}
    previous_broken = previous.broken_fingerprints_by_slug if previous else {}
    records_by_slug: dict[str, TaskRecord] = {}
    broken_fingerprints_by_slug: dict[str, TaskFingerprint] = {}
    has_changes = previous is None

    for task_directory in task_directories:
        slug = task_directory.name
        is_known = slug in previous_records or slug in previous_broken
        if is_known and slugs_to_check is not None and slug not in slugs_to_check:
            if slug in previous_records:
                records_by_slug[slug] = previous_records[slug]
            else:
                broken_fingerprints_by_slug[slug] = previous_broken[slug]
            continue
        try:
            fingerprint = compute_task_fingerprint(task_directory)
        except OSError:
            has_changes = True
            continue
        previous_record = previous_records.get(slug)
        if previous_record is not None and previous_record.fingerprint == fingerprint:
            records_by_slug[slug] = previous_record
            continue
        if previous_broken.get(slug) == fingerprint:
            broken_fingerprints_by_slug[slug] = fingerprint
            continue
        has_changes = True
        try:
            records_by_slug[slug] = index_task_directory(task_directory, fingerprint)
        except (TaskIndexError, OSError, UnicodeDecodeError) as index_error:
            broken_fingerprints_by_slug[slug] = fingerprint
            logger.warning("skipping unreadable task folder", extra={"slug": slug, "reason": str(index_error)})

    if not has_changes and records_by_slug.keys() == previous_records.keys() and previous is not None:
        if broken_fingerprints_by_slug.keys() == previous_broken.keys():
            return previous
    return _build_snapshot(records_by_slug, broken_fingerprints_by_slug)


def _build_snapshot(
    records_by_slug: dict[str, TaskRecord], broken_fingerprints_by_slug: dict[str, TaskFingerprint]
) -> CatalogSnapshot:
    ordered_records = tuple(sorted(records_by_slug.values(), key=lambda record: record.sort_key))
    grouped_records: dict[str, list[TaskRecord]] = {}
    for record in ordered_records:
        if record.category:
            grouped_records.setdefault(record.category, []).append(record)
    snapshot = CatalogSnapshot(
        sequence=next(_snapshot_sequence),
        records_by_slug=records_by_slug,
        ordered_records=ordered_records,
        records_by_category={category: tuple(records) for category, records in grouped_records.items()},
        broken_fingerprints_by_slug=broken_fingerprints_by_slug,
    )
    logger.info("task catalog indexed", extra={"taskCount": len(ordered_records), "sequence": snapshot.sequence})
    return snapshot


def _list_task_directories(tasks_directory: Path) -> list[Path]:
    try:
        with os.scandir(tasks_directory) as directory_entries:
            return [
                Path(directory_entry.path)
                for directory_entry in directory_entries
                if directory_entry.is_dir(follow_symlinks=False) and VALID_TASK_SLUG.match(directory_entry.name)
            ]
    except FileNotFoundError:
        return []
