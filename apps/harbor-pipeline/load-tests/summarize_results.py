"""Print Markdown tables from ``results/<label>-summary.json`` files written by run_load_test.py.

Usage: python load-tests/summarize_results.py baseline optimized
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RESULTS_DIRECTORY = Path(__file__).resolve().parent / "results"
KEY_ENDPOINTS = ("GET /tasks (list)", "GET /tasks/[slug]", "GET /tasks/[slug]/files/[kind]")


def format_stage_overview(stages: list[dict]) -> str:
    lines = [
        "| Users | Requests | Requests/s | Error rate | p50 ms | p95 ms | p99 ms | Peak SSE streams | Peak RSS MB |"
        " Avg / peak server CPU % |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for stage in stages:
        aggregated = next(row for row in stage["endpoints"] if row["name"] == "Aggregated")
        error_rate = aggregated["failures"] / max(1, aggregated["requests"]) * 100
        lines.append(
            f"| {stage['users']} | {aggregated['requests']} | {aggregated['requestsPerSecond']} | {error_rate:.2f}% |"
            f" {aggregated['p50']} | {aggregated['p95']} | {aggregated['p99']} | {stage['peakEventStreams']} |"
            f" {stage['peakRssMegabytes']} | {stage['averageServerCpuPercent']} / {stage['peakServerCpuPercent']} |"
        )
    return "\n".join(lines)


def format_endpoint_table(stages: list[dict]) -> str:
    lines = ["| Users | Endpoint | Requests | Failures | p50 ms | p95 ms | p99 ms | Requests/s |",
             "|---:|---|---:|---:|---:|---:|---:|---:|"]
    for stage in stages:
        for row in stage["endpoints"]:
            if row["name"] == "Aggregated":
                continue
            marker = " **" if row["name"] in KEY_ENDPOINTS else " "
            lines.append(
                f"| {stage['users']} |{marker}{row['name']}{marker.strip() and '** ' or ' '}| {row['requests']} |"
                f" {row['failures']} | {row['p50']} | {row['p95']} | {row['p99']} | {row['requestsPerSecond']} |"
            )
    return "\n".join(lines)


def main(labels: list[str]) -> None:
    for label in labels:
        stages = json.loads((RESULTS_DIRECTORY / f"{label}-summary.json").read_text(encoding="utf-8"))
        print(f"### {label}\n")
        print(format_stage_overview(stages))
        print()
        print(format_endpoint_table(stages))
        print()


if __name__ == "__main__":
    main(sys.argv[1:])
