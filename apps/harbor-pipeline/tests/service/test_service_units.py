"""Unit tests for the rate limiter, cursor codec, mutation report parser and output parser."""

from __future__ import annotations

import pytest

from harbor_pipeline.service.cursor_codec import decode_cursor, encode_cursor
from harbor_pipeline.service.envelope import ApiError
from harbor_pipeline.service.mutation_report_parser import parse_mutation_report
from harbor_pipeline.service.rate_limiter import TokenBucketRateLimiter
from harbor_pipeline.service.run_output_parser import extract_output_summary


def test_token_bucket_allows_burst_then_reports_retry_delay() -> None:
    rate_limiter = TokenBucketRateLimiter(capacity=2, refill_per_second=0.5)
    assert rate_limiter.try_acquire("client-a") == 0
    assert rate_limiter.try_acquire("client-a") == 0
    retry_after_seconds = rate_limiter.try_acquire("client-a")
    assert 0 < retry_after_seconds <= 2.0
    assert rate_limiter.try_acquire("client-b") == 0


def test_token_bucket_bounds_tracked_clients() -> None:
    rate_limiter = TokenBucketRateLimiter(capacity=1, refill_per_second=0.001, maximum_tracked_clients=3)
    for client_number in range(10):
        rate_limiter.try_acquire(f"client-{client_number}")
    assert len(rate_limiter._buckets_by_client) <= 3


def test_cursor_round_trip_and_rejection() -> None:
    cursor = encode_cursor([-1700000000.5, "click-task"])
    assert decode_cursor(cursor, expected_length=2) == [-1700000000.5, "click-task"]
    with pytest.raises(ApiError):
        decode_cursor("%%%", expected_length=2)
    with pytest.raises(ApiError):
        decode_cursor(encode_cursor([1]), expected_length=2)


def test_mutation_report_parser_accepts_several_shapes() -> None:
    from_counts = parse_mutation_report({"tasks": {"a": {"mutants": [{"killed": True}, {"status": "survived"}]}}})
    assert from_counts.kill_rates_by_slug == {"a": 0.5} and from_counts.overall_kill_rate == 0.5
    from_percent = parse_mutation_report({"kill_rate": 80, "tasks": [{"slug": "b", "killRate": 75}]})
    assert from_percent.overall_kill_rate == 0.8 and from_percent.kill_rates_by_slug == {"b": 0.75}
    pipeline_shape = parse_mutation_report({"total_mutants": 167, "total_killed": 151, "overall_kill_rate": 0.9042,
                                            "tasks": [{"slug": "c", "total_mutants": 40, "killed": 38}]})
    assert (pipeline_shape.killed_count, pipeline_shape.total_count) == (151, 167)
    assert pipeline_shape.kill_rates_by_slug == {"c": 0.95}
    assert parse_mutation_report({}).overall_kill_rate is None


def test_output_parser_extracts_final_json_document() -> None:
    lines = ["[info] working", "[", '  {"slug": "x", "title": "X", "task_dir": "/abs/path"}', "]"]
    assert extract_output_summary(lines) == [{"slug": "x", "title": "X"}]
    evidence_lines = ['{"total_tasks": 3, "all_nop_zero": true, "tasks": [1, 2]}']
    assert extract_output_summary(evidence_lines) == {"totalTasks": 3, "allNopZero": True}
    assert extract_output_summary(["no json here"]) is None


def test_catalog_indexer_rotates_fingerprint_checks_but_sees_new_tasks_immediately(tasks_directory) -> None:
    from harbor_pipeline.service.task_catalog import CatalogIndexer

    from .conftest import write_task_folder

    indexer = CatalogIndexer(tasks_directory, fingerprint_window_size=10)
    snapshot = indexer.rebuild(None)
    assert len(snapshot.ordered_records) == 25
    write_task_folder(tasks_directory, "click-added", "types", 1)
    assert "click-added" in indexer.rebuild(snapshot).records_by_slug
    snapshot = indexer.rebuild(None)
    (tasks_directory / "click-task-07" / "instruction.md").write_bytes(b"# Changed title\n")
    seen_titles = []
    for _pass_number in range(3):
        snapshot = indexer.rebuild(snapshot)
        seen_titles.append(snapshot.records_by_slug["click-task-07"].title)
    assert "Changed title" in seen_titles
