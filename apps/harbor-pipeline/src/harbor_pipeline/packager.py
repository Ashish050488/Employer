"""Harbor 0.25.x task package assembler and static linter integration."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import toml
from harbor.cli.lint import _selected_rules as harbor_selected_rules
from harbor.lint.models import LintConfig, LintFinding
from harbor.lint.task import lint_task
from harbor.models.task.config import TaskConfig

from . import task_grader
from .config import PYTEST_VERSION, SUPPORTED_NETWORK_MODES, VERIFIER_NETWORK_MODE, FoundationConfig
from .repo_manager import RegressionCollection

GRADE_PY_SOURCE = Path(task_grader.__file__).read_text(encoding="utf-8")
FEATURE_TEST_PREFIX = "test_feature_"
# Harbor package names use the `org/name` form.
TASK_PACKAGE_ORGANIZATION = "task-factory"
TASK_PACKAGE_AUTHOR = "Task Factory Pipeline"


@dataclass(frozen=True)
class PackagedTask:
    """Metadata and validation status of a packaged Harbor task directory."""

    slug: str
    task_dir: Path
    lint_errors: list[str]
    config_valid: bool


def slug_to_snake(slug: str, repo_prefix: str = "click-") -> str:
    """Convert ``click-help-option-sections`` to ``help_option_sections``."""
    stem = slug[len(repo_prefix):] if slug.startswith(repo_prefix) else slug
    snake = re.sub(r"[^0-9a-zA-Z]+", "_", stem).strip("_").lower()
    return snake or "task"


def normalize_test_filename(slug: str) -> str:
    """The grader only copies ``tests/test_feature_*.py``, so the name is forced."""
    return f"{FEATURE_TEST_PREFIX}{slug_to_snake(slug)}.py"


def write_lf(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as file_handle:
        file_handle.write(content)


def build_dockerfile(foundation: FoundationConfig, base_commit: str) -> str:
    """Dockerfile that builds the upstream repository at exactly ``base_commit``.

    Only the base commit is fetched (depth 1) and the remote is removed, so the agent
    cannot read upstream history written after the starting commit.
    """
    lines = [
        f"FROM {foundation.docker_base_image}",
        "",
        "RUN apt-get update \\",
        "    && apt-get install -y --no-install-recommends git \\",
        "    && rm -rf /var/lib/apt/lists/*",
        "",
        "WORKDIR /app",
        "",
        "RUN git init -q /app \\",
        f"    && git -C /app remote add origin {foundation.repo_url} \\",
        f"    && git -C /app fetch -q --depth 1 origin {base_commit} \\",
        "    && git -C /app checkout -q --detach FETCH_HEAD \\",
        "    && git -C /app remote remove origin \\",
        f'    && pip install --no-cache-dir -e /app "pytest=={PYTEST_VERSION}"',
    ]
    return "\n".join(lines) + "\n"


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
    regression: RegressionCollection | None = None,
    upstream_refs_checked: list[str] | None = None,
    tags: list[str] | None = None,
    verifier_network_mode: str = VERIFIER_NETWORK_MODE,
) -> str:
    """Build and validate a Harbor 0.25.x task.toml string."""
    if verifier_network_mode not in SUPPORTED_NETWORK_MODES:
        raise ValueError(f"Unsupported verifier network mode {verifier_network_mode!r}")
    metadata: dict[str, Any] = {
        "repo": foundation.repo,
        "repo_url": foundation.repo_url,
        "base_commit": base_commit,
        "release_tag": foundation.default_tag,
        "license": foundation.license,
        "language": foundation.language,
        "test_runner": foundation.test_runner,
        "pytest_version": PYTEST_VERSION,
        "category": category,
        "difficulty": difficulty,
        "generator_mode": generator_mode,
        "tags": tags or [foundation.slug, category],
        # The verifier must share the agent's container to see its edits under /app,
        # so Harbor's shared-verifier advisory is intentionally ignored.
        "harbor": {"lint": {"ignore": ["shared-verifier"]}},
    }
    if upstream_refs_checked:
        metadata["upstream_refs_checked"] = upstream_refs_checked
    if regression is not None:
        metadata["regression"] = {
            "selection": "all tests passing at base_commit (no sampling)",
            "count": len(regression.node_ids),
            "collected_on": regression.platform_name,
            "python_version": regression.python_version,
            "pytest_version": regression.pytest_version,
            "skipped_on_collection_host": regression.skipped_count,
            "excluded": regression.excluded,
        }
    payload: dict[str, Any] = {
        "schema_version": "1.4",
        "task": {
            "name": f"{TASK_PACKAGE_ORGANIZATION}/{slug}",
            "version": "1.0.0",
            "description": description or title,
            "keywords": ["track-1", foundation.slug, category],
            "authors": [{"name": TASK_PACKAGE_AUTHOR}],
        },
        "metadata": metadata,
        "verifier": {
            "timeout_sec": 900.0,
            "environment_mode": "shared",
            # The grader only runs pytest locally; it never needs the network.
            "network_mode": verifier_network_mode,
        },
        "agent": {
            "timeout_sec": 1800.0,
        },
        "environment": {
            # Agents may need to reach their model API, so the baseline stays public.
            "network_mode": "public",
            "build_timeout_sec": 900.0,
            "os": "linux",
        },
    }
    toml_text = toml.dumps(payload)
    TaskConfig.model_validate_toml(toml_text)
    return toml_text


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
    test_code: str,
    fail_to_pass: list[str],
    pass_to_pass: list[str],
    generator_mode: str,
    regression: RegressionCollection | None = None,
    upstream_refs_checked: list[str] | None = None,
    verifier_network_mode: str = VERIFIER_NETWORK_MODE,
) -> PackagedTask:
    """Materialize a complete Harbor 0.25.x task package and lint it."""
    if len(base_commit) != 40:
        raise ValueError(f"base_commit must be a 40-char SHA, got {base_commit!r}")
    if not solution_patch.strip():
        raise ValueError("solution_patch must not be empty")
    if not fail_to_pass:
        raise ValueError("fail_to_pass must contain at least one test node ID")

    test_filename = normalize_test_filename(slug)
    expected_prefix = f"tests/{test_filename}::"
    wrong_ids = [node_id for node_id in fail_to_pass if not node_id.startswith(expected_prefix)]
    if wrong_ids:
        raise ValueError(f"fail_to_pass ids must live in tests/{test_filename}: {wrong_ids[:3]}")

    task_dir = output_dir / slug
    environment_dir = task_dir / "environment"
    solution_dir = task_dir / "solution"
    tests_dir = task_dir / "tests"
    for stale_test in tests_dir.glob(f"{FEATURE_TEST_PREFIX}*.py") if tests_dir.exists() else []:
        if stale_test.name != test_filename:
            stale_test.unlink()

    write_lf(task_dir / "instruction.md", instruction_md.rstrip() + "\n")
    write_lf(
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
            regression=regression,
            upstream_refs_checked=upstream_refs_checked,
            verifier_network_mode=verifier_network_mode,
        ),
    )
    write_lf(environment_dir / "Dockerfile", build_dockerfile(foundation, base_commit))

    write_lf(solution_dir / "solution.patch", solution_patch.rstrip("\n") + "\n")
    write_lf(
        solution_dir / "solve.sh",
        "#!/bin/bash\nset -euo pipefail\n\ncd /app\ngit apply /solution/solution.patch\n",
    )

    write_lf(tests_dir / test_filename, test_code.rstrip() + "\n")
    write_lf(tests_dir / "fail_to_pass.json", json.dumps(fail_to_pass, indent=2) + "\n")
    write_lf(tests_dir / "pass_to_pass.json", json.dumps(pass_to_pass, indent=2) + "\n")
    write_lf(tests_dir / "grade.py", GRADE_PY_SOURCE)
    write_lf(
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

    lint_errors = lint_task_directory(task_dir)
    return PackagedTask(
        slug=slug,
        task_dir=task_dir,
        lint_errors=lint_errors,
        config_valid=not lint_errors,
    )


def lint_task_directory(task_dir: Path) -> list[str]:
    """Run Harbor's static task linter with exactly the rules ``harbor lint`` selects.

    Rule selection honours ``[metadata.harbor.lint]`` in task.toml, as the CLI does.
    """
    selected_rules = harbor_selected_rules(task_dir.resolve(), LintConfig())
    findings: list[LintFinding] = lint_task(task_dir, selected_rules=selected_rules)
    return [f"[{finding.rule.value}] {finding.message}" for finding in findings]
