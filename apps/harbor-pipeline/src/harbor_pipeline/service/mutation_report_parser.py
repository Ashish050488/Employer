"""Tolerant reader for ``mutation-report.json``.

The mutation module is developed in parallel, so this accepts the shapes it is likely to emit:
per-task ``kill_rate`` / ``killRate``, ``killed`` + ``total`` counters, or a ``mutants`` list whose
entries carry ``killed: bool`` or ``status: "killed"``. Tasks may be a list (with ``slug``) or a
dict keyed by slug. Rates above 1 are treated as percentages.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

_RATE_KEYS = ("kill_rate", "killRate", "mutation_kill_rate", "mutationKillRate", "score")
_KILLED_KEYS = ("killed", "total_killed", "mutants_killed", "killed_count", "killedCount", "mutantsKilled")
_TOTAL_KEYS = ("total", "mutants_total", "total_mutants", "mutant_count", "mutantCount", "mutantsTotal")
_OVERALL_RATE_KEYS = ("overall_kill_rate", "overallKillRate", "kill_rate", "killRate", "mutation_kill_rate")


@dataclass(frozen=True)
class MutationTotals:
    overall_kill_rate: float | None = None
    killed_count: int | None = None
    total_count: int | None = None
    kill_rates_by_slug: dict[str, float] = field(default_factory=dict)


def parse_mutation_report(report: dict[str, Any]) -> MutationTotals:
    kill_rates_by_slug: dict[str, float] = {}
    killed_sum = 0
    total_sum = 0
    has_counts = False
    for slug, task_entry in _iterate_task_entries(report.get("tasks") or report.get("results") or []):
        killed_count, total_count = _extract_counts(task_entry)
        rate = _normalize_rate(_first_number(task_entry, _RATE_KEYS))
        if rate is None and killed_count is not None and total_count:
            rate = killed_count / total_count
        if rate is not None:
            kill_rates_by_slug[slug] = round(rate, 4)
        if killed_count is not None and total_count is not None:
            has_counts = True
            killed_sum += killed_count
            total_sum += total_count

    summary_section = report.get("summary") if isinstance(report.get("summary"), dict) else {}
    overall_rate = _normalize_rate(_first_number(report, _OVERALL_RATE_KEYS))
    if overall_rate is None:
        overall_rate = _normalize_rate(_first_number(summary_section, _OVERALL_RATE_KEYS))
    reported_killed = _first_number(report, _KILLED_KEYS) or _first_number(summary_section, _KILLED_KEYS)
    reported_total = _first_number(report, _TOTAL_KEYS) or _first_number(summary_section, _TOTAL_KEYS)
    killed_total = int(reported_killed) if reported_killed is not None else (killed_sum if has_counts else None)
    mutant_total = int(reported_total) if reported_total is not None else (total_sum if has_counts else None)
    if overall_rate is None and killed_total is not None and mutant_total:
        overall_rate = killed_total / mutant_total
    if overall_rate is None and kill_rates_by_slug:
        overall_rate = sum(kill_rates_by_slug.values()) / len(kill_rates_by_slug)
    return MutationTotals(
        overall_kill_rate=round(overall_rate, 4) if overall_rate is not None else None,
        killed_count=killed_total,
        total_count=mutant_total,
        kill_rates_by_slug=kill_rates_by_slug,
    )


def _iterate_task_entries(tasks: Any):
    if isinstance(tasks, dict):
        for slug, task_entry in tasks.items():
            if isinstance(task_entry, dict):
                yield str(slug), task_entry
    elif isinstance(tasks, list):
        for task_entry in tasks:
            if isinstance(task_entry, dict):
                slug = task_entry.get("slug") or task_entry.get("task") or task_entry.get("name")
                if slug:
                    yield str(slug), task_entry


def _extract_counts(task_entry: dict[str, Any]) -> tuple[int | None, int | None]:
    killed_count = _first_number(task_entry, _KILLED_KEYS)
    total_count = _first_number(task_entry, _TOTAL_KEYS)
    mutants = task_entry.get("mutants")
    if isinstance(mutants, list) and (killed_count is None or total_count is None):
        mutant_entries = [mutant for mutant in mutants if isinstance(mutant, dict)]
        killed_count = sum(1 for mutant in mutant_entries if _is_killed(mutant))
        total_count = len(mutant_entries)
    if killed_count is None or total_count is None:
        return None, None
    return int(killed_count), int(total_count)


def _is_killed(mutant: dict[str, Any]) -> bool:
    if isinstance(mutant.get("killed"), bool):
        return mutant["killed"]
    return str(mutant.get("status", mutant.get("outcome", ""))).lower() == "killed"


def _first_number(source: dict[str, Any], keys: tuple[str, ...]) -> float | None:
    for key in keys:
        candidate = source.get(key)
        if isinstance(candidate, (int, float)) and not isinstance(candidate, bool):
            return float(candidate)
    return None


def _normalize_rate(rate: float | None) -> float | None:
    if rate is None:
        return None
    return rate / 100.0 if rate > 1.0 else rate
