"""Task list/detail read model: catalog records joined with validation and mutation evidence."""

from __future__ import annotations

from bisect import bisect_right
from collections import OrderedDict
from typing import Any

from .cursor_codec import decode_cursor, encode_cursor
from .envelope import ApiError
from .evidence_reader import EvidenceSnapshot
from .snapshot_refresher import SnapshotRefresher
from .task_catalog import CatalogSnapshot
from .task_indexer import TaskRecord

MAXIMUM_CACHED_FILTERS = 256


class TaskQueryService:
    def __init__(
        self,
        catalog_refresher: SnapshotRefresher[CatalogSnapshot],
        evidence_refresher: SnapshotRefresher[EvidenceSnapshot],
    ) -> None:
        self.catalog_refresher = catalog_refresher
        self.evidence_refresher = evidence_refresher
        self._summary_cache_key: tuple[int, object] | None = None
        self._summaries_by_slug: dict[str, dict[str, Any]] = {}
        self._details_by_slug: dict[str, dict[str, Any]] = {}
        self._filter_cache_sequence = -1
        self._filtered_records_by_query: OrderedDict[tuple[str | None, str | None], tuple[TaskRecord, ...]] = (
            OrderedDict()
        )

    async def list_task_summaries(
        self, *, cursor: str | None, page_size: int, category: str | None, search: str | None
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        catalog, evidence = await self._load_snapshots()
        filtered_records = self._filter_records(catalog, category, search)
        start_index = 0
        if cursor:
            created_at_sort_value, slug = decode_cursor(cursor, expected_length=2)
            if not isinstance(created_at_sort_value, (int, float)) or not isinstance(slug, str):
                raise ApiError(400, "INVALID_CURSOR", "The pagination cursor is malformed or expired.")
            start_index = bisect_right(
                filtered_records, (float(created_at_sort_value), slug), key=lambda record: record.sort_key
            )
        page_records = filtered_records[start_index : start_index + page_size]
        has_more = start_index + page_size < len(filtered_records)
        next_cursor = encode_cursor(list(page_records[-1].sort_key)) if has_more and page_records else None
        summaries_by_slug = self._get_summaries(catalog, evidence)
        page_summaries = [summaries_by_slug[record.slug] for record in page_records]
        return page_summaries, {"nextCursor": next_cursor, "pageSize": page_size, "total": len(filtered_records)}

    async def get_task_detail(self, slug: str) -> dict[str, Any]:
        catalog, evidence = await self._load_snapshots()
        summaries_by_slug = self._get_summaries(catalog, evidence)
        cached_detail = self._details_by_slug.get(slug)
        if cached_detail is not None:
            return cached_detail
        record = catalog.records_by_slug.get(slug)
        if record is None:
            raise task_not_found_error(slug)
        detail = {
            **summaries_by_slug[slug],
            "description": record.description,
            "instructionMarkdown": record.instruction_markdown,
            "taskToml": record.task_toml,
            "failToPass": list(record.fail_to_pass),
            "passToPass": list(record.pass_to_pass_sample),
            "passToPassSampleSize": len(record.pass_to_pass_sample),
            "featureTestFiles": list(record.feature_test_files),
        }
        self._details_by_slug[slug] = detail
        return detail

    async def get_data_version(self) -> tuple[int, object]:
        """Changes whenever any task folder or evidence file changes; used as a response cache key."""
        catalog, evidence = await self._load_snapshots()
        return (catalog.sequence, evidence.version)

    async def get_task_record(self, slug: str) -> TaskRecord:
        catalog = await self.catalog_refresher.get()
        record = catalog.records_by_slug.get(slug)
        if record is None:
            raise task_not_found_error(slug)
        return record

    async def list_categories(self) -> list[str]:
        catalog = await self.catalog_refresher.get()
        return sorted(catalog.records_by_category)

    async def _load_snapshots(self) -> tuple[CatalogSnapshot, EvidenceSnapshot]:
        return await self.catalog_refresher.get(), await self.evidence_refresher.get()

    def _filter_records(
        self, catalog: CatalogSnapshot, category: str | None, search: str | None
    ) -> tuple[TaskRecord, ...]:
        if catalog.sequence != self._filter_cache_sequence:
            self._filtered_records_by_query.clear()
            self._filter_cache_sequence = catalog.sequence
        normalized_search = search.strip().lower() if search and search.strip() else None
        normalized_category = category.strip() if category and category.strip() else None
        cache_key = (normalized_category, normalized_search)
        cached_records = self._filtered_records_by_query.get(cache_key)
        if cached_records is not None:
            self._filtered_records_by_query.move_to_end(cache_key)
            return cached_records
        candidate_records = (
            catalog.records_by_category.get(normalized_category, ())
            if normalized_category
            else catalog.ordered_records
        )
        if normalized_search:
            candidate_records = tuple(
                record for record in candidate_records if normalized_search in record.search_text
            )
        self._filtered_records_by_query[cache_key] = candidate_records
        if len(self._filtered_records_by_query) > MAXIMUM_CACHED_FILTERS:
            self._filtered_records_by_query.popitem(last=False)
        return candidate_records

    def _get_summaries(self, catalog: CatalogSnapshot, evidence: EvidenceSnapshot) -> dict[str, dict[str, Any]]:
        cache_key = (catalog.sequence, evidence.version)
        if cache_key != self._summary_cache_key:
            self._summaries_by_slug = {
                record.slug: build_task_summary(record, evidence) for record in catalog.ordered_records
            }
            self._details_by_slug = {}
            self._summary_cache_key = cache_key
        return self._summaries_by_slug


def build_task_summary(record: TaskRecord, evidence: EvidenceSnapshot) -> dict[str, Any]:
    return {
        "slug": record.slug,
        "title": record.title,
        "category": record.category,
        "difficulty": record.difficulty,
        "generatorMode": record.generator_mode,
        "baseCommit": record.base_commit,
        "releaseTag": record.release_tag,
        "createdAt": record.created_at,
        "failToPassCount": len(record.fail_to_pass),
        "passToPassCount": record.pass_to_pass_count,
        "latestValidation": evidence.validations_by_slug.get(record.slug),
        "mutationKillRate": evidence.kill_rates_by_slug.get(record.slug),
    }


def task_not_found_error(slug: str) -> ApiError:
    return ApiError(404, "TASK_NOT_FOUND", f"No task with slug '{slug}'.")
