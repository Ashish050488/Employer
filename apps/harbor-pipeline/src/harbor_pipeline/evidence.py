"""Append-only JSON Lines evidence with summaries regenerated from the stream.

Every trial is appended to ``evidence/runs.jsonl`` the moment it finishes, so long
runs stream results and a crash never loses completed work. ``evidence.json`` and
``evidence.md`` are always derived from the JSONL file.
"""

from __future__ import annotations

import json
import threading
import uuid
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

RUNS_FILENAME = "runs.jsonl"
GENERATION_FILENAME = "generation.jsonl"


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_run_id(prefix: str) -> str:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{prefix}-{timestamp}-{uuid.uuid4().hex[:6]}"


class JsonlWriter:
    """Thread-safe appender; each record is flushed as one line."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: dict[str, Any]) -> None:
        line = json.dumps(record, sort_keys=True, ensure_ascii=False)
        with self._lock:
            with self.path.open("a", encoding="utf-8", newline="\n") as file_handle:
                file_handle.write(line + "\n")
                file_handle.flush()


def iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    """Yield records lazily, skipping a truncated last line left by a crash."""
    if not path.exists():
        return
    with path.open(encoding="utf-8") as file_handle:
        for line in file_handle:
            stripped = line.strip()
            if not stripped:
                continue
            try:
                yield json.loads(stripped)
            except json.JSONDecodeError:
                continue


def latest_run_id(path: Path, kind: str = "trial") -> str | None:
    latest: str | None = None
    for record in iter_jsonl(path):
        if record.get("kind") == kind:
            latest = record.get("run_id")
    return latest


def summarize_validation_run(runs_path: Path, run_id: str) -> dict[str, Any]:
    """Build the evidence.json payload for one validation run from the JSONL stream."""
    run_header: dict[str, Any] = {}
    tasks_by_slug: dict[str, dict[str, Any]] = {}
    for record in iter_jsonl(runs_path):
        if record.get("run_id") != run_id:
            continue
        kind = record.get("kind")
        if kind == "run_start":
            run_header = record
        elif kind == "task_lint":
            task = tasks_by_slug.setdefault(record["slug"], _empty_task(record["slug"]))
            task.update(
                category=record.get("category", "unknown"),
                difficulty=record.get("difficulty", "unknown"),
                generator_mode=record.get("generator_mode", "unknown"),
                task_dir=record.get("task_dir"),
                base_commit=record.get("base_commit"),
                lint_passed=not record.get("lint_errors"),
                lint_errors=record.get("lint_errors", []),
            )
        elif kind == "trial":
            task = tasks_by_slug.setdefault(record["slug"], _empty_task(record["slug"]))
            key = "nop_runs" if record["agent"] == "nop" else "oracle_runs"
            task[key].append({field: record.get(field) for field in TRIAL_FIELDS})

    tasks = [tasks_by_slug[slug] for slug in sorted(tasks_by_slug)]
    for task in tasks:
        for key in ("nop_runs", "oracle_runs"):
            task[key].sort(key=lambda trial: trial.get("trial_index") or 0)
        task["repeatable_nop_zero"] = bool(task["nop_runs"]) and all(
            trial["passed_expectation"] for trial in task["nop_runs"]
        )
        task["repeatable_oracle_one"] = bool(task["oracle_runs"]) and all(
            trial["passed_expectation"] for trial in task["oracle_runs"]
        )
    failures = [
        {"slug": task["slug"], **trial}
        for task in tasks
        for trial in task["nop_runs"] + task["oracle_runs"]
        if not trial["passed_expectation"]
    ]
    return {
        "run_id": run_id,
        "generated_at": run_header.get("started_at", utc_now()),
        "foundation_repo": run_header.get("foundation_repo"),
        "base_commit": run_header.get("base_commit"),
        "execution_mode": run_header.get("execution_mode"),
        "docker_available": run_header.get("docker_available"),
        "repeat_trials": run_header.get("repeat_trials"),
        "parallel_jobs": run_header.get("parallel_jobs", 1),
        "total_tasks": len(tasks),
        "distinct_categories": sorted({task["category"] for task in tasks}),
        "all_lint_passed": all(task["lint_passed"] for task in tasks),
        "all_nop_zero": all(task["repeatable_nop_zero"] for task in tasks),
        "all_oracle_one": all(task["repeatable_oracle_one"] for task in tasks),
        "total_trial_seconds": round(
            sum(
                trial.get("duration_seconds") or 0.0
                for task in tasks
                for trial in task["nop_runs"] + task["oracle_runs"]
            ),
            2,
        ),
        "failed_trials": failures,
        "tasks": tasks,
    }


TRIAL_FIELDS = (
    "agent",
    "trial_index",
    "reward",
    "regression_passed",
    "regression_count",
    "feature_passed",
    "feature_total",
    "passed_expectation",
    "mode",
    "duration_seconds",
    "error",
    "log_path",
)


def _empty_task(slug: str) -> dict[str, Any]:
    return {
        "slug": slug,
        "task_dir": f"tasks/{slug}",
        "category": "unknown",
        "difficulty": "unknown",
        "generator_mode": "unknown",
        "base_commit": None,
        "lint_passed": False,
        "lint_errors": [],
        "nop_runs": [],
        "oracle_runs": [],
    }


def render_validation_markdown(evidence: dict[str, Any]) -> str:
    lines = [
        "# Harbor Track 1 Validation Evidence",
        "",
        "Generated from `evidence/runs.jsonl` (append-only, one line per trial).",
        "",
        f"- **Run ID**: `{evidence['run_id']}`",
        f"- **Foundation Repo**: `{evidence['foundation_repo']}`",
        f"- **Base Commit**: `{evidence['base_commit']}`",
        f"- **Execution Mode**: `{evidence['execution_mode']}`",
        f"- **Repeat Trials per Agent**: `{evidence['repeat_trials']}`",
        f"- **Parallel Jobs**: `{evidence['parallel_jobs']}`",
        f"- **Total Tasks**: `{evidence['total_tasks']}`",
        f"- **Distinct Categories**: `{', '.join(evidence['distinct_categories'])}`",
        f"- **All Harbor Lint Passed**: `{evidence['all_lint_passed']}`",
        f"- **All `nop` Runs = 0.0**: `{evidence['all_nop_zero']}`",
        f"- **All `oracle` Runs = 1.0**: `{evidence['all_oracle_one']}`",
        f"- **Total Trial Time (s)**: `{evidence['total_trial_seconds']}`",
        "",
        "| Task | Category | Generator | Lint | `nop` rewards | `oracle` rewards | Regression tests | Feature tests (oracle) | Mean trial s |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for task in evidence["tasks"]:
        nop_rewards = ", ".join(str(trial["reward"]) for trial in task["nop_runs"])
        oracle_rewards = ", ".join(str(trial["reward"]) for trial in task["oracle_runs"])
        all_trials = task["nop_runs"] + task["oracle_runs"]
        durations = [trial.get("duration_seconds") or 0.0 for trial in all_trials]
        mean_duration = round(sum(durations) / len(durations), 1) if durations else 0.0
        regression_counts = {trial.get("regression_count") for trial in all_trials}
        oracle_feature = task["oracle_runs"][0] if task["oracle_runs"] else {}
        lines.append(
            f"| `{task['slug']}` | `{task['category']}` | `{task['generator_mode']}` | "
            f"{'PASS' if task['lint_passed'] else 'FAIL'} | {nop_rewards} | {oracle_rewards} | "
            f"{', '.join(str(count) for count in sorted(regression_counts, key=str))} | "
            f"{oracle_feature.get('feature_passed')}/{oracle_feature.get('feature_total')} | {mean_duration} |"
        )
    lines += ["", "## Failed trials", ""]
    if evidence["failed_trials"]:
        for failure in evidence["failed_trials"]:
            lines.append(
                f"- `{failure['slug']}` {failure['agent']} trial {failure['trial_index']}: "
                f"reward={failure['reward']} error={failure.get('error')!r} log=`{failure.get('log_path')}`"
            )
    else:
        lines.append("None in this run.")
    history = evidence.get("failure_history") or []
    if history:
        lines += [
            "",
            "## Validation history (all runs in `evidence/runs.jsonl`)",
            "",
            "Failed runs are kept on purpose: they document defects the pipeline caught and the",
            "repairs that followed. Generation-time rejections are in `evidence/generation.jsonl`.",
            "",
            "| Run | Mode | Trials | Unexpected | Details |",
            "| --- | --- | --- | --- | --- |",
        ]
        for entry in history:
            details = "; ".join(
                f"`{slug}`: {', '.join(failures)}" for slug, failures in entry["unexpected_by_slug"].items()
            ) or "-"
            lines.append(
                f"| `{entry['run_id']}` | `{entry['execution_mode']}` | {entry['trials']} | "
                f"{entry['unexpected']} | {details} |"
            )
    lines.append("")
    return "\n".join(lines)


def summarize_failure_history(runs_path: Path) -> list[dict[str, Any]]:
    """Per validation run: how many trials missed their expected reward, and where."""
    history_by_run: dict[str, dict[str, Any]] = {}
    for record in iter_jsonl(runs_path):
        run_id = record.get("run_id")
        if not run_id:
            continue
        if record.get("kind") == "run_start":
            history_by_run.setdefault(run_id, {
                "run_id": run_id, "started_at": record.get("started_at"),
                "execution_mode": record.get("execution_mode"), "trials": 0,
                "unexpected": 0, "unexpected_by_slug": {},
            })
        elif record.get("kind") == "trial" and run_id in history_by_run:
            entry = history_by_run[run_id]
            entry["trials"] += 1
            if not record.get("passed_expectation"):
                entry["unexpected"] += 1
                slug_failures = entry["unexpected_by_slug"].setdefault(record.get("slug", "?"), [])
                slug_failures.append(
                    f"{record.get('agent')}#{record.get('trial_index')} reward={record.get('reward')} "
                    f"regression_passed={record.get('regression_passed')}"
                )
    return list(history_by_run.values())


def write_validation_summaries(evidence_dir: Path, run_id: str) -> dict[str, Any]:
    evidence = summarize_validation_run(evidence_dir / RUNS_FILENAME, run_id)
    evidence["failure_history"] = summarize_failure_history(evidence_dir / RUNS_FILENAME)
    (evidence_dir / "evidence.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (evidence_dir / "evidence.md").write_text(
        render_validation_markdown(evidence), encoding="utf-8", newline="\n"
    )
    return evidence
