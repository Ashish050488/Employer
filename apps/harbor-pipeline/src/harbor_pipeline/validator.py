"""Validation matrix (Harbor Docker + local worktree grading) with streamed evidence."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import time
import tomllib
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .config import (
    DEFAULT_EVIDENCE_DIR,
    DEFAULT_FOUNDATION,
    DEFAULT_JOBS_DIR,
    DEFAULT_LOGS_DIR,
    FoundationConfig,
    to_pipeline_relative,
)
from .evidence import RUNS_FILENAME, JsonlWriter, new_run_id, utc_now, write_validation_summaries
from .packager import lint_task_directory
from .process_runner import run_streamed
from .repo_manager import build_worktree_path, create_worktree, ensure_base_repo, remove_worktree

EXPECTED_REWARD_BY_AGENT = {"nop": 0.0, "oracle": 1.0}
REWARD_TOLERANCE = 1e-6


@dataclass
class TrialRunSummary:
    """Result of one validation pass (nop or oracle)."""

    agent: str
    trial_index: int
    reward: float | None
    regression_passed: bool | None
    regression_count: int | None
    feature_passed: int | None
    feature_total: int | None
    passed_expectation: bool
    mode: str
    duration_seconds: float
    log_path: str
    error: str | None = None


@dataclass(frozen=True)
class TaskPackage:
    slug: str
    task_dir: Path
    base_commit: str
    metadata: dict[str, Any]


def docker_available() -> bool:
    """Return True if Docker CLI is present and the daemon responds."""
    if not shutil.which("docker"):
        return False
    process = subprocess.run(["docker", "info"], capture_output=True, text=True)
    return process.returncode == 0


def iter_task_packages(tasks_dir: Path, foundation: FoundationConfig) -> Iterator[TaskPackage]:
    """Yield every task directory that has a task.toml, in a stable order."""
    for task_dir in sorted(tasks_dir.iterdir()):
        config_path = task_dir / "task.toml"
        if not task_dir.is_dir() or not config_path.is_file():
            continue
        config = tomllib.loads(config_path.read_text(encoding="utf-8"))
        metadata = config.get("metadata", {})
        yield TaskPackage(
            slug=task_dir.name,
            task_dir=task_dir,
            base_commit=metadata.get("base_commit", foundation.base_commit),
            metadata=metadata,
        )


def reward_matches(agent: str, reward: float | None) -> bool:
    return reward is not None and abs(reward - EXPECTED_REWARD_BY_AGENT[agent]) < REWARD_TOLERANCE


def summary_from_grade_report(
    *,
    agent: str,
    trial_index: int,
    report: dict[str, Any] | None,
    reward: float | None,
    mode: str,
    duration_seconds: float,
    log_path: Path,
    error: str | None = None,
) -> TrialRunSummary:
    report = report or {}
    regression_passed = report.get("regression_passed")
    passed = reward_matches(agent, reward) and (regression_passed is not False)
    return TrialRunSummary(
        agent=agent,
        trial_index=trial_index,
        reward=reward,
        regression_passed=regression_passed,
        regression_count=report.get("regression_count"),
        feature_passed=report.get("feature_passed"),
        feature_total=report.get("feature_total"),
        passed_expectation=passed,
        mode=mode,
        duration_seconds=duration_seconds,
        log_path=to_pipeline_relative(log_path),
        error=error,
    )


# ---------------------------------------------------------------------------
# Docker / Harbor mode
# ---------------------------------------------------------------------------


def extract_harbor_reward(job_output_dir: Path) -> float | None:
    for result_file in sorted(job_output_dir.rglob("result.json")):
        try:
            data = json.loads(result_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        rewards = (data.get("verifier_result") or {}).get("rewards")
        if isinstance(rewards, dict) and "reward" in rewards:
            value = rewards["reward"]
            return float(value) if value is not None else None
    for reward_file in sorted(job_output_dir.rglob("reward.txt")):
        raw = reward_file.read_text(encoding="utf-8").strip()
        if raw:
            return float(raw)
    return None


def extract_harbor_grade_report(job_output_dir: Path) -> dict[str, Any] | None:
    """Find the grader's ``grade_report.json`` that Harbor copied out of /logs/verifier."""
    for report_file in sorted(job_output_dir.rglob("grade_report.json")):
        try:
            return json.loads(report_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
    return None


def run_harbor_trial(
    *,
    harbor_executable: str,
    package: TaskPackage,
    agent: str,
    jobs_dir: Path,
    logs_dir: Path,
    trial_index: int,
) -> TrialRunSummary:
    run_output = jobs_dir / f"{package.slug}-{agent}-run{trial_index}"
    if run_output.exists():
        shutil.rmtree(run_output, ignore_errors=True)
    log_path = logs_dir / f"{package.slug}-{agent}-{trial_index}.log"
    result = run_streamed(
        [
            harbor_executable, "run", "-p", str(package.task_dir), "-a", agent,
            "-k", "1", "-o", str(run_output), "--no-delete", "-y",
        ],
        cwd=package.task_dir.parent,
        log_path=log_path,
    )
    reward = extract_harbor_reward(run_output)
    error = None
    if result.return_code != 0:
        error = f"harbor run exited {result.return_code}"
    elif reward is None:
        error = "no reward found (environment crash)"
    summary = summary_from_grade_report(
        agent=agent,
        trial_index=trial_index,
        report=extract_harbor_grade_report(run_output),
        reward=reward,
        mode="harbor-docker",
        duration_seconds=result.duration_seconds,
        log_path=log_path,
        error=error,
    )
    if result.return_code != 0:
        summary.passed_expectation = False
    return summary


# ---------------------------------------------------------------------------
# Local worktree mode
# ---------------------------------------------------------------------------


def grade_worktree(
    *,
    worktree_dir: Path,
    task_dir: Path,
    python_executable: str,
    log_path: Path,
) -> tuple[dict[str, Any] | None, float]:
    """Run the task's own ``tests/grade.py`` against a checkout; return (report, seconds)."""
    reward_file = worktree_dir / ".harbor_reward" / "reward.txt"
    result = run_streamed(
        [
            python_executable, str(task_dir / "tests" / "grade.py"),
            "--repo", str(worktree_dir),
            "--tests-dir", str(task_dir / "tests"),
            "--reward-file", str(reward_file),
        ],
        cwd=worktree_dir,
        log_path=log_path,
    )
    report_file = reward_file.parent / "grade_report.json"
    if result.return_code != 0 or not report_file.is_file():
        return None, result.duration_seconds
    return json.loads(report_file.read_text(encoding="utf-8")), result.duration_seconds


def apply_patch(worktree_dir: Path, patch_path: Path) -> None:
    subprocess.run(
        ["git", "apply", "--whitespace=nowarn", str(patch_path.resolve())],
        cwd=str(worktree_dir),
        check=True,
        capture_output=True,
        text=True,
    )


def run_local_trial(
    *,
    repo_dir: Path,
    package: TaskPackage,
    agent: str,
    trial_index: int,
    python_executable: str,
    logs_dir: Path,
) -> TrialRunSummary:
    worktree_dir = build_worktree_path(repo_dir, f"verify-{package.slug}-{agent}-{trial_index}")
    log_path = logs_dir / f"{package.slug}-{agent}-{trial_index}.log"
    started_at = time.monotonic()
    create_worktree(repo_dir, package.base_commit, worktree_dir)
    try:
        if agent == "oracle":
            apply_patch(worktree_dir, package.task_dir / "solution" / "solution.patch")
        report, _ = grade_worktree(
            worktree_dir=worktree_dir,
            task_dir=package.task_dir,
            python_executable=python_executable,
            log_path=log_path,
        )
        error = None if report is not None else "grader crashed (null reward)"
        return summary_from_grade_report(
            agent=agent,
            trial_index=trial_index,
            report=report,
            reward=float(report["reward"]) if report is not None else None,
            mode="local-worktree",
            duration_seconds=round(time.monotonic() - started_at, 3),
            log_path=log_path,
            error=error,
        )
    except subprocess.CalledProcessError as error:
        return summary_from_grade_report(
            agent=agent, trial_index=trial_index, report=None, reward=None,
            mode="local-worktree", duration_seconds=round(time.monotonic() - started_at, 3),
            log_path=log_path, error=f"git apply failed: {error.stderr.strip()[:500]}",
        )
    finally:
        remove_worktree(repo_dir, worktree_dir)


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def resolve_harbor_executable(python_executable: str) -> str:
    candidate = Path(python_executable).parent / ("harbor.exe" if sys.platform == "win32" else "harbor")
    if candidate.exists():
        return str(candidate)
    return shutil.which("harbor") or "harbor"


def validate_tasks(
    *,
    tasks_dir: Path,
    foundation: FoundationConfig = DEFAULT_FOUNDATION,
    evidence_dir: Path = DEFAULT_EVIDENCE_DIR,
    jobs_dir: Path = DEFAULT_JOBS_DIR,
    logs_dir: Path = DEFAULT_LOGS_DIR,
    repeat: int = 2,
    use_docker: bool | None = None,
    python_executable: str = sys.executable,
    parallel_jobs: int = 1,
) -> dict[str, Any]:
    """Validate every task package; stream trials to ``runs.jsonl``; write summaries."""
    has_docker = docker_available() if use_docker is None else use_docker
    execution_mode = "harbor-docker" if has_docker else "local-worktree"
    harbor_executable = resolve_harbor_executable(python_executable)
    repo_dir, _ = ensure_base_repo(foundation)

    run_id = new_run_id("validate")
    run_logs_dir = logs_dir / "validate" / run_id
    writer = JsonlWriter(evidence_dir / RUNS_FILENAME)
    writer.append({
        "kind": "run_start", "run_id": run_id, "started_at": utc_now(),
        "foundation_repo": foundation.repo, "base_commit": foundation.base_commit,
        "execution_mode": execution_mode, "docker_available": has_docker,
        "repeat_trials": repeat, "parallel_jobs": parallel_jobs,
    })

    trial_specs: list[tuple[TaskPackage, str, int]] = []
    for package in iter_task_packages(tasks_dir, foundation):
        writer.append({
            "kind": "task_lint", "run_id": run_id, "slug": package.slug,
            "task_dir": to_pipeline_relative(package.task_dir),
            "base_commit": package.base_commit,
            "category": str(package.metadata.get("category", "unknown")),
            "difficulty": str(package.metadata.get("difficulty", "unknown")),
            "generator_mode": str(package.metadata.get("generator_mode", "unknown")),
            "lint_errors": lint_task_directory(package.task_dir),
        })
        for trial_index in range(1, repeat + 1):
            for agent in ("nop", "oracle"):
                trial_specs.append((package, agent, trial_index))

    def run_trial(package: TaskPackage, agent: str, trial_index: int) -> TrialRunSummary:
        if has_docker:
            return run_harbor_trial(
                harbor_executable=harbor_executable, package=package, agent=agent,
                jobs_dir=jobs_dir, logs_dir=run_logs_dir, trial_index=trial_index,
            )
        return run_local_trial(
            repo_dir=repo_dir, package=package, agent=agent, trial_index=trial_index,
            python_executable=python_executable, logs_dir=run_logs_dir,
        )

    def record(package: TaskPackage, summary: TrialRunSummary) -> None:
        writer.append({"kind": "trial", "run_id": run_id, "slug": package.slug, "at": utc_now(), **asdict(summary)})
        status = "ok" if summary.passed_expectation else "UNEXPECTED"
        print(
            f"[validate] {package.slug} {summary.agent}#{summary.trial_index}: "
            f"reward={summary.reward} ({status}, {summary.duration_seconds}s)",
            file=sys.stderr,
        )

    with ThreadPoolExecutor(max_workers=max(1, parallel_jobs)) as executor:
        futures = {executor.submit(run_trial, *spec): spec for spec in trial_specs}
        for future in as_completed(futures):
            package, agent, trial_index = futures[future]
            try:
                summary = future.result()
            except Exception as error:  # noqa: BLE001 - recorded as a failed trial
                summary = TrialRunSummary(
                    agent=agent, trial_index=trial_index, reward=None, regression_passed=None,
                    regression_count=None, feature_passed=None, feature_total=None,
                    passed_expectation=False, mode=execution_mode, duration_seconds=0.0,
                    log_path="", error=f"{type(error).__name__}: {error}",
                )
            record(package, summary)

    return write_validation_summaries(evidence_dir, run_id)
