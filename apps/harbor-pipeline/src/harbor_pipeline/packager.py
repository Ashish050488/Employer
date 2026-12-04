"""Harbor 0.25.x task package assembler and static linter integration."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import toml
from harbor.lint.models import DEFAULT_RULES, LintFinding, LintRule
from harbor.lint.task import lint_task
from harbor.models.task.config import TaskConfig

from .config import FoundationConfig


@dataclass(frozen=True)
class PackagedTask:
    """Metadata and validation status of a packaged Harbor task directory."""

    slug: str
    task_dir: Path
    lint_errors: list[str]
    config_valid: bool


GRADE_PY_SOURCE = r'''"""Track 1 fail-to-pass & pass-to-pass pytest grader for Harbor."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def _run_pytest(repo_dir: Path, node_ids: list[str]) -> tuple[int, str]:
    env = os.environ.copy()
    src_dir = repo_dir / "src"
    env["PYTHONPATH"] = str(src_dir) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short", *node_ids],
        cwd=str(repo_dir),
        env=env,
        capture_output=True,
        text=True,
    )
    return proc.returncode, (proc.stdout + "\n" + proc.stderr).strip()


def grade(repo_dir: Path, tests_dir: Path, reward_file: Path) -> dict[str, object]:
    fail_to_pass: list[str] = json.loads(
        (tests_dir / "fail_to_pass.json").read_text(encoding="utf-8")
    )
    pass_to_pass: list[str] = json.loads(
        (tests_dir / "pass_to_pass.json").read_text(encoding="utf-8")
    )

    copied_files: list[Path] = []
    target_tests_dir = repo_dir / "tests"
    target_tests_dir.mkdir(parents=True, exist_ok=True)
    for test_file in sorted(tests_dir.glob("test_feature_*.py")):
        dest = target_tests_dir / test_file.name
        shutil.copy2(test_file, dest)
        copied_files.append(dest)

    try:
        regression_passed = True
        regression_output = ""
        if pass_to_pass:
            rc, regression_output = _run_pytest(repo_dir, pass_to_pass)
            regression_passed = rc == 0

        passed_features = 0
        feature_results: dict[str, bool] = {}
        for node_id in fail_to_pass:
            rc, _ = _run_pytest(repo_dir, [node_id])
            ok = rc == 0
            feature_results[node_id] = ok
            if ok:
                passed_features += 1

        total_features = len(fail_to_pass)
        if not regression_passed or total_features == 0:
            reward = 0.0
        elif passed_features == total_features:
            reward = 1.0
        else:
            reward = round(passed_features / total_features, 6)

        reward_file.parent.mkdir(parents=True, exist_ok=True)
        reward_file.write_text(f"{reward}\n", encoding="utf-8")

        report = {
            "reward": reward,
            "regression_passed": regression_passed,
            "regression_count": len(pass_to_pass),
            "feature_passed": passed_features,
            "feature_total": total_features,
            "feature_results": feature_results,
            "regression_tail": regression_output[-1000:] if not regression_passed else "",
        }
        report_file = reward_file.parent / "grade_report.json"
        report_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report
    finally:
        for dest in copied_files:
            if dest.exists():
                dest.unlink()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--tests-dir", type=Path, required=True)
    parser.add_argument("--reward-file", type=Path, required=True)
    args = parser.parse_args()
    report = grade(args.repo, args.tests_dir, args.reward_file)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
'''


def _write_lf(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)


def build_task_toml(
    *,
    slug: str,
    title: str,
    description: str,
    category: str,
    difficulty: str,
    foundation: FoundationConfig,
    base_commit: str,
    generator_mode: str,
    tags: list[str] | None = None,
) -> str:
    """Build and validate a Harbor 0.25.x task.toml string."""
    payload: dict[str, Any] = {
        "schema_version": "1.4",
        "task": {
            "name": f"jobmesh/{slug}",
            "version": "1.0.0",
            "description": description or title,
            "keywords": ["track-1", foundation.slug, category],
            "authors": [{"name": "JobMesh Pipeline", "email": "dev@jobmesh.in"}],
        },
        "metadata": {
            "repo": foundation.repo,
            "repo_url": foundation.repo_url,
            "base_commit": base_commit,
            "release_tag": foundation.default_tag,
            "license": foundation.license,
            "language": foundation.language,
            "test_runner": foundation.test_runner,
            "category": category,
            "difficulty": difficulty,
            "generator_mode": generator_mode,
            "tags": tags or [foundation.slug, category],
        },
        "verifier": {
            "timeout_sec": 600.0,
            "environment_mode": "shared",
        },
        "agent": {
            "timeout_sec": 600.0,
        },
        "environment": {
            "network_mode": "public",
            "build_timeout_sec": 600.0,
            "os": "linux",
        },
    }
    toml_str = toml.dumps(payload)
    # Validate through Harbor's own Pydantic TaskConfig model.
    TaskConfig.model_validate_toml(toml_str)
    return toml_str


def package_harbor_task(
    *,
    output_dir: Path,
    slug: str,
    title: str,
    description: str,
    category: str,
    difficulty: str,
    foundation: FoundationConfig,
    base_commit: str,
    instruction_md: str,
    solution_patch: str,
    test_filename: str,
    test_code: str,
    fail_to_pass: list[str],
    pass_to_pass: list[str],
    generator_mode: str,
) -> PackagedTask:
    """Materialize a complete Harbor 0.25.x task package and lint it."""
    if len(base_commit) != 40:
        raise ValueError(f"base_commit must be a 40-char SHA, got {base_commit!r}")
    if not solution_patch.strip():
        raise ValueError("solution_patch must not be empty")
    if not fail_to_pass:
        raise ValueError("fail_to_pass must contain at least one test node ID")

    task_dir = output_dir / slug
    env_dir = task_dir / "environment"
    sol_dir = task_dir / "solution"
    tests_dir = task_dir / "tests"

    _write_lf(task_dir / "instruction.md", instruction_md.rstrip() + "\n")
    _write_lf(
        task_dir / "task.toml",
        build_task_toml(
            slug=slug,
            title=title,
            description=description,
            category=category,
            difficulty=difficulty,
            foundation=foundation,
            base_commit=base_commit,
            generator_mode=generator_mode,
        ),
    )

    dockerfile = (
        f"FROM {foundation.docker_base_image}\n\n"
        "RUN apt-get update \\\n"
        "    && apt-get install -y --no-install-recommends git \\\n"
        "    && rm -rf /var/lib/apt/lists/*\n\n"
        "WORKDIR /app\n\n"
        f"RUN git clone {foundation.repo_url} /app \\\n"
        f"    && git checkout {base_commit} \\\n"
        '    && pip install --no-cache-dir -e . "pytest==8.4.1"\n'
    )
    _write_lf(env_dir / "Dockerfile", dockerfile)

    patch_text = solution_patch.rstrip("\n") + "\n"
    _write_lf(sol_dir / "solution.patch", patch_text)
    _write_lf(
        sol_dir / "solve.sh",
        "#!/bin/bash\nset -euo pipefail\n\ncd /app\ngit apply /solution/solution.patch\n",
    )

    _write_lf(tests_dir / test_filename, test_code.rstrip() + "\n")
    _write_lf(tests_dir / "fail_to_pass.json", json.dumps(fail_to_pass, indent=2) + "\n")
    _write_lf(tests_dir / "pass_to_pass.json", json.dumps(pass_to_pass, indent=2) + "\n")
    _write_lf(tests_dir / "grade.py", GRADE_PY_SOURCE)
    _write_lf(
        tests_dir / "test.sh",
        (
            "#!/bin/bash\n"
            "set -uo pipefail\n\n"
            "mkdir -p /logs/verifier\n"
            "python /tests/grade.py \\\n"
            "  --repo /app \\\n"
            "  --tests-dir /tests \\\n"
            "  --reward-file /logs/verifier/reward.txt\n"
            "exit 0\n"
        ),
    )

    findings: list[LintFinding] = lint_task(
        task_dir,
        selected_rules=DEFAULT_RULES - {LintRule.SHARED_VERIFIER},
    )
    lint_errors = [f"[{f.rule.value}] {f.message}" for f in findings]

    return PackagedTask(
        slug=slug,
        task_dir=task_dir,
        lint_errors=lint_errors,
        config_valid=len(lint_errors) == 0,
    )
