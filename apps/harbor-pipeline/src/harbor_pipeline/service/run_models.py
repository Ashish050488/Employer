"""Run domain model, statuses and the step plan each run kind executes."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any


class RunStatus:
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLED = "cancelled"


ALL_RUN_STATUSES = (RunStatus.QUEUED, RunStatus.RUNNING, RunStatus.SUCCEEDED, RunStatus.FAILED, RunStatus.CANCELLED)
ACTIVE_RUN_STATUSES = frozenset({RunStatus.QUEUED, RunStatus.RUNNING})
RUN_KINDS = ("generate", "validate", "mutate", "run-all")
GENERATION_MODES = ("auto", "llm", "blueprint")
DEFAULT_GENERATE_COUNT = 3
DEFAULT_GENERATION_MODE = "auto"
DEFAULT_VALIDATION_REPEAT = 2


def utc_now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


def parse_iso_timestamp(timestamp: str | None) -> datetime | None:
    return datetime.fromisoformat(timestamp) if timestamp else None


@dataclass(frozen=True, slots=True)
class RunStep:
    name: str
    arguments: tuple[str, ...]


@dataclass(slots=True)
class RunRecord:
    run_id: str
    kind: str
    status: str
    parameters: dict[str, Any]
    parameter_fingerprint: str
    created_at: str
    idempotency_key: str | None = None
    client_address: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    completed_steps: int = 0
    total_steps: int = 0
    current_step: str | None = None
    result_summary: dict[str, Any] | None = field(default=None)

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_RUN_STATUSES

    def calculate_duration_milliseconds(self) -> int | None:
        started_at = parse_iso_timestamp(self.started_at)
        if started_at is None:
            return None
        finished_at = parse_iso_timestamp(self.finished_at) or datetime.now(UTC)
        return max(0, int((finished_at - started_at).total_seconds() * 1000))

    def to_summary(self) -> dict[str, Any]:
        return {
            "runId": self.run_id,
            "kind": self.kind,
            "status": self.status,
            "parameters": self.parameters,
            "createdAt": self.created_at,
            "startedAt": self.started_at,
            "finishedAt": self.finished_at,
            "durationMs": self.calculate_duration_milliseconds(),
            "progress": {
                "completedSteps": self.completed_steps,
                "totalSteps": self.total_steps,
                "currentStep": self.current_step,
            },
            "resultSummary": self.result_summary,
        }


def normalize_run_parameters(kind: str, count: int | None, mode: str | None, repeat: int | None) -> dict[str, Any]:
    """Keep only the parameters a kind uses, with defaults filled in (so fingerprints are stable)."""
    generate_parameters = {"count": count or DEFAULT_GENERATE_COUNT, "mode": mode or DEFAULT_GENERATION_MODE}
    validate_parameters = {"repeat": repeat or DEFAULT_VALIDATION_REPEAT}
    if kind == "generate":
        return generate_parameters
    if kind == "validate":
        return validate_parameters
    if kind == "run-all":
        return {**generate_parameters, **validate_parameters}
    return {}


def compute_parameter_fingerprint(kind: str, parameters: dict[str, Any]) -> str:
    canonical_form = json.dumps({"kind": kind, "parameters": parameters}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical_form.encode("utf-8")).hexdigest()


def build_step_plan(kind: str, parameters: dict[str, Any]) -> list[RunStep]:
    """Map a run kind to pipeline CLI invocations. ``run-all`` runs each stage separately for progress."""
    generate_step = RunStep(
        "generate", ("generate", "--count", str(parameters.get("count")), "--mode", str(parameters.get("mode")))
    )
    validate_step = RunStep("validate", ("validate", "--repeat", str(parameters.get("repeat"))))
    mutate_step = RunStep("mutate", ("mutate",))
    if kind == "generate":
        return [generate_step]
    if kind == "validate":
        return [validate_step]
    if kind == "mutate":
        return [mutate_step]
    if kind == "run-all":
        return [RunStep("init-base", ("init-base",)), generate_step, validate_step, mutate_step]
    raise ValueError(f"unknown run kind: {kind}")
