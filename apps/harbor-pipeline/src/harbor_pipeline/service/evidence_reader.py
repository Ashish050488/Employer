"""Parse ``evidence/evidence.json`` and ``evidence/mutation-report.json`` into a cached snapshot."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .mutation_report_parser import MutationTotals, parse_mutation_report

logger = logging.getLogger("harbor_pipeline.service.evidence")

EVIDENCE_FILE_NAME = "evidence.json"
MUTATION_REPORT_FILE_NAME = "mutation-report.json"
EvidenceVersion = tuple[tuple[int, int] | None, tuple[int, int] | None]


@dataclass(frozen=True)
class EvidenceSnapshot:
    version: EvidenceVersion
    validations_by_slug: dict[str, dict[str, Any]] = field(default_factory=dict)
    kill_rates_by_slug: dict[str, float] = field(default_factory=dict)
    summary: dict[str, Any] = field(default_factory=dict)


def compute_evidence_version(evidence_directory: Path) -> EvidenceVersion:
    return (
        _stat_signature(evidence_directory / EVIDENCE_FILE_NAME),
        _stat_signature(evidence_directory / MUTATION_REPORT_FILE_NAME),
    )


def rebuild_evidence_snapshot(evidence_directory: Path, previous: EvidenceSnapshot | None) -> EvidenceSnapshot:
    version = compute_evidence_version(evidence_directory)
    if previous is not None and previous.version == version:
        return previous
    evidence = _read_json_object(evidence_directory / EVIDENCE_FILE_NAME) or {}
    mutation_report = _read_json_object(evidence_directory / MUTATION_REPORT_FILE_NAME)
    mutation_totals = parse_mutation_report(mutation_report) if mutation_report is not None else MutationTotals()

    validations_by_slug = {}
    evidence_execution_mode = evidence.get("execution_mode")
    for task_evidence in evidence.get("tasks") or []:
        if isinstance(task_evidence, dict) and task_evidence.get("slug"):
            validations_by_slug[str(task_evidence["slug"])] = _build_latest_validation(
                task_evidence, evidence_execution_mode, evidence.get("generated_at")
            )

    categories = evidence.get("distinct_categories") or []
    summary = {
        "totalTasks": int(evidence.get("total_tasks") or len(validations_by_slug)),
        "distinctCategories": list(categories),
        "distinctCategoryCount": len(categories),
        "allNopZero": bool(evidence.get("all_nop_zero", False)),
        "allOracleOne": bool(evidence.get("all_oracle_one", False)),
        "allLintPassed": bool(evidence.get("all_lint_passed", False)),
        "mutationKillRate": mutation_totals.overall_kill_rate,
        "mutantsKilled": mutation_totals.killed_count,
        "mutantsTotal": mutation_totals.total_count,
        "lastValidatedAt": evidence.get("generated_at"),
        "executionMode": evidence_execution_mode,
        "repeatTrials": evidence.get("repeat_trials"),
        "baseCommit": evidence.get("base_commit"),
        "foundationRepository": evidence.get("foundation_repo"),
    }
    return EvidenceSnapshot(
        version=version,
        validations_by_slug=validations_by_slug,
        kill_rates_by_slug=dict(mutation_totals.kill_rates_by_slug),
        summary=summary,
    )


def _build_latest_validation(
    task_evidence: dict[str, Any], evidence_execution_mode: str | None, validated_at: str | None
) -> dict[str, Any]:
    nop_runs = task_evidence.get("nop_runs") or []
    oracle_runs = task_evidence.get("oracle_runs") or []
    execution_mode = evidence_execution_mode or next(
        (trial.get("mode") for trial in [*nop_runs, *oracle_runs] if isinstance(trial, dict) and trial.get("mode")),
        None,
    )
    return {
        "nopRewards": [_reward_of(trial) for trial in nop_runs],
        "oracleRewards": [_reward_of(trial) for trial in oracle_runs],
        "lintPassed": bool(task_evidence.get("lint_passed", False)),
        "executionMode": execution_mode,
        "validatedAt": validated_at,
    }


def _reward_of(trial: Any) -> float | None:
    if not isinstance(trial, dict) or trial.get("reward") is None:
        return None
    try:
        return float(trial["reward"])
    except (TypeError, ValueError):
        return None


def _stat_signature(path: Path) -> tuple[int, int] | None:
    try:
        file_stat = path.stat()
    except OSError:
        return None
    return (file_stat.st_mtime_ns, file_stat.st_size)


def _read_json_object(path: Path) -> dict[str, Any] | None:
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as read_error:
        logger.warning("evidence file unreadable", extra={"path": path.name, "reason": str(read_error)})
        return None
    return parsed if isinstance(parsed, dict) else None
