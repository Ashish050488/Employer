"""Validation matrix (Harbor Docker + local worktree grading) and evidence report."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tomllib
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from harbor.lint.models import DEFAULT_RULES, LintRule
from harbor.lint.task import lint_task

from .config import DEFAULT_EVIDENCE_DIR, DEFAULT_FOUNDATION, DEFAULT_JOBS_DIR, FoundationConfig
from .packager import GRADE_PY_SOURCE
from .repo_manager import create_worktree, ensure_base_repo, remove_worktree


@dataclass
class TrialRunSummary:
    """Result of one validation pass (nop or oracle)."""

    agent: str
    trial_index: int
    reward: float | None
    regression_passed: bool | None
    feature_passed: int | None
    feature_total: int | None
    passed_expectation: bool
    mode: str


@dataclass
class TaskValidationReport:
    """Aggregated validation evidence for a single Harbor task package."""

    slug: str
    task_dir: str
    base_commit: str
    category: str
    difficulty: str
    lint_passed: bool
    lint_errors: list[str]
    nop_runs: list[TrialRunSummary]
    oracle_runs: list[TrialRunSummary]
    repeatable_nop_zero: bool
    repeatable_oracle_one: bool


def docker_available() -> bool:
    """Return True if Docker CLI is present and the daemon responds."""
    if not shutil.which("docker"):
        return False
    proc = subprocess.run(["docker", "info"], capture_output=True, text=True)
    return proc.returncode == 0


def _extract_harbor_reward(job_output_dir: Path) -> float | None:
    for result_file in sorted(job_output_dir.rglob("result.json")):
        try:
            data = json.loads(result_file.read_text(encoding="utf-8"))
        except Exception:
            continue
        rewards = (data.get("verifier_result") or {}).get("rewards")
        if isinstance(rewards, dict) and "reward" in rewards:
            val = rewards["reward"]
            return float(val) if val is not None else None
    for reward_txt in sorted(job_output_dir.rglob("reward.txt")):
        raw = reward_txt.read_text(encoding="utf-8").strip()
        if raw:
            return float(raw)
    return None


def _run_harbor_pass(
    *,
    harbor_exe: str,
    task_dir: Path,
    agent: str,
    out_dir: Path,
    trial_index: int,
) -> TrialRunSummary:
    run_out = out_dir / f"{task_dir.name}-{agent}-run{trial_index}"
    if run_out.exists():
        shutil.rmtree(run_out, ignore_errors=True)
    proc = subprocess.run(
        [
            harbor_exe,
            "run",
            "-p",
            str(task_dir),
            "-a",
            agent,
            "-k",
            "1",
            "-o",
            str(run_out),
            "--no-delete",
            "-y",
        ],
        capture_output=True,
        text=True,
    )
    reward = _extract_harbor_reward(run_out)
    expected = 0.0 if agent == "nop" else 1.0
    passed = proc.returncode == 0 and reward is not None and abs(reward - expected) < 1e-6
    return TrialRunSummary(
        agent=agent,
        trial_index=trial_index,
        reward=reward,
        regression_passed=None,
        feature_passed=None,
        feature_total=None,
        passed_expectation=passed,
        mode="harbor-docker",
    )


def _run_local_worktree_pass(
    *,
    repo_dir: Path,
    base_commit: str,
    task_dir: Path,
    agent: str,
    trial_index: int,
    python_exe: str,
) -> TrialRunSummary:
    worktree_dir = repo_dir.parent / f"verify-{task_dir.name}-{agent}-{trial_index}"
    reward_file = worktree_dir / ".harbor_reward" / "reward.txt"
    create_worktree(repo_dir, base_commit, worktree_dir)
    try:
        if agent == "oracle":
            patch_path = task_dir / "solution" / "solution.patch"
            subprocess.run(
                ["git", "apply", str(patch_path)],
                cwd=str(worktree_dir),
                check=True,
                capture_output=True,
                text=True,
            )

        grade_script = task_dir / "tests" / "grade.py"
        if not grade_script.exists():
            grade_script.write_text(GRADE_PY_SOURCE, encoding="utf-8")

        proc = subprocess.run(
            [
                python_exe,
                str(grade_script),
                "--repo",
                str(worktree_dir),
                "--tests-dir",
                str(task_dir / "tests"),
                "--reward-file",
                str(reward_file),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        report = json.loads(proc.stdout)
        reward = float(report["reward"])
        expected = 0.0 if agent == "nop" else 1.0
        passed = (
            bool(report["regression_passed"])
            and abs(reward - expected) < 1e-6
        )
        return TrialRunSummary(
            agent=agent,
            trial_index=trial_index,
            reward=reward,
            regression_passed=bool(report["regression_passed"]),
            feature_passed=int(report["feature_passed"]),
            feature_total=int(report["feature_total"]),
            passed_expectation=passed,
            mode="local-worktree",
        )
    finally:
        remove_worktree(repo_dir, worktree_dir)


def validate_tasks(
    *,
    tasks_dir: Path,
    foundation: FoundationConfig = DEFAULT_FOUNDATION,
    evidence_dir: Path = DEFAULT_EVIDENCE_DIR,
    jobs_dir: Path = DEFAULT_JOBS_DIR,
    repeat: int = 2,
    use_docker: bool | None = None,
    python_exe: str = sys.executable,
) -> dict[str, Any]:
    """Validate all Harbor task packages under `tasks_dir` and emit an evidence report."""
    has_docker = docker_available() if use_docker is None else use_docker
    harbor_exe = str(Path(python_exe).parent / ("harbor.exe" if sys.platform == "win32" else "harbor"))
    if not Path(harbor_exe).exists():
        harbor_exe = shutil.which("harbor") or "harbor"

    repo_dir, _ = ensure_base_repo(foundation)
    task_reports: list[TaskValidationReport] = []

    for task_dir in sorted(tasks_dir.iterdir()):
        if not task_dir.is_dir() or not (task_dir / "task.toml").is_file():
            continue

        cfg = tomllib.loads((task_dir / "task.toml").read_text(encoding="utf-8"))
        meta = cfg.get("metadata", {})
        base_commit = meta.get("base_commit", foundation.base_commit)

        findings = lint_task(
            task_dir,
            selected_rules=DEFAULT_RULES - {LintRule.SHARED_VERIFIER},
        )
        lint_errors = [f"[{f.rule.value}] {f.message}" for f in findings]

        nop_runs: list[TrialRunSummary] = []
        oracle_runs: list[TrialRunSummary] = []

        for idx in range(1, repeat + 1):
            if has_docker:
                nop_runs.append(
                    _run_harbor_pass(
                        harbor_exe=harbor_exe,
                        task_dir=task_dir,
                        agent="nop",
                        out_dir=jobs_dir,
                        trial_index=idx,
                    )
                )
                oracle_runs.append(
                    _run_harbor_pass(
                        harbor_exe=harbor_exe,
                        task_dir=task_dir,
                        agent="oracle",
                        out_dir=jobs_dir,
                        trial_index=idx,
                    )
                )
            else:
                nop_runs.append(
                    _run_local_worktree_pass(
                        repo_dir=repo_dir,
                        base_commit=base_commit,
                        task_dir=task_dir,
                        agent="nop",
                        trial_index=idx,
                        python_exe=python_exe,
                    )
                )
                oracle_runs.append(
                    _run_local_worktree_pass(
                        repo_dir=repo_dir,
                        base_commit=base_commit,
                        task_dir=task_dir,
                        agent="oracle",
                        trial_index=idx,
                        python_exe=python_exe,
                    )
                )

        task_reports.append(
            TaskValidationReport(
                slug=task_dir.name,
                task_dir=str(task_dir),
                base_commit=base_commit,
                category=str(meta.get("category", "unknown")),
                difficulty=str(meta.get("difficulty", "unknown")),
                lint_passed=len(lint_errors) == 0,
                lint_errors=lint_errors,
                nop_runs=nop_runs,
                oracle_runs=oracle_runs,
                repeatable_nop_zero=all(r.passed_expectation for r in nop_runs),
                repeatable_oracle_one=all(r.passed_expectation for r in oracle_runs),
            )
        )

    evidence = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "foundation_repo": foundation.repo,
        "base_commit": foundation.base_commit,
        "execution_mode": "harbor-docker" if has_docker else "local-worktree",
        "docker_available": has_docker,
        "repeat_trials": repeat,
        "total_tasks": len(task_reports),
        "distinct_categories": sorted({r.category for r in task_reports}),
        "all_lint_passed": all(r.lint_passed for r in task_reports),
        "all_nop_zero": all(r.repeatable_nop_zero for r in task_reports),
        "all_oracle_one": all(r.repeatable_oracle_one for r in task_reports),
        "tasks": [asdict(r) for r in task_reports],
    }

    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "evidence.json").write_text(
        json.dumps(evidence, indent=2) + "\n", encoding="utf-8"
    )
    (evidence_dir / "evidence.md").write_text(
        _render_markdown_evidence(evidence), encoding="utf-8"
    )
    return evidence


def _render_markdown_evidence(evidence: dict[str, Any]) -> str:
    lines = [
        "# Harbor Track 1 Validation Evidence",
        "",
        f"- **Foundation Repo**: `{evidence['foundation_repo']}`",
        f"- **Base Commit**: `{evidence['base_commit']}`",
        f"- **Execution Mode**: `{evidence['execution_mode']}`",
        f"- **Repeat Trials per Agent**: `{evidence['repeat_trials']}`",
        f"- **Total Tasks**: `{evidence['total_tasks']}`",
        f"- **Distinct Categories**: `{', '.join(evidence['distinct_categories'])}`",
        f"- **All Harbor Lint Passed**: `{evidence['all_lint_passed']}`",
        f"- **All `nop` Runs = 0.0**: `{evidence['all_nop_zero']}`",
        f"- **All `oracle` Runs = 1.0**: `{evidence['all_oracle_one']}`",
        "",
        "| Task | Category | Lint | `nop` Rewards | `oracle` Rewards |",
        "| --- | --- | --- | --- | --- |",
    ]
    for task in evidence["tasks"]:
        nop_vals = ", ".join(str(r["reward"]) for r in task["nop_runs"])
        oracle_vals = ", ".join(str(r["reward"]) for r in task["oracle_runs"])
        lint_label = "PASS" if task["lint_passed"] else "FAIL"
        lines.append(
            f"| `{task['slug']}` | `{task['category']}` | {lint_label} | {nop_vals} | {oracle_vals} |"
        )
    lines.append("")
    return "\n".join(lines)
