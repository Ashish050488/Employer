"""Automated tests for harbor_pipeline packaging, novelty, and grading."""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

from harbor.models.task.config import TaskConfig

from harbor_pipeline.blueprints import BLUEPRINTS
from harbor_pipeline.config import CLICK_FOUNDATION
from harbor_pipeline.novelty import check_task_novelty
from harbor_pipeline.packager import package_harbor_task


def test_novelty_rejects_existing_symbol_and_similar_tasks():
    res_symbol = check_task_novelty(
        slug="click-choice",
        title="Add Choice type",
        description="A choice parameter type",
        proposed_symbols=["Choice"],
        exported_symbols=["Choice", "Command"],
        recent_commits=[],
        existing_tasks=[],
    )
    assert not res_symbol.accepted

    res_dup = check_task_novelty(
        slug="click-duration-v2",
        title="Add Duration type",
        description="Parse human-readable duration strings into timedelta with bounds",
        proposed_symbols=["DurationV2"],
        exported_symbols=["Command"],
        recent_commits=[],
        existing_tasks=[
            (
                "click-duration-param-type",
                "Parse human-readable duration strings into timedelta with bounds and shell completion",
            )
        ],
        similarity_threshold=0.4,
    )
    assert not res_dup.accepted


def test_package_harbor_task_passes_task_config_and_harbor_lint(tmp_path: Path):
    bp = BLUEPRINTS[0]
    packaged = package_harbor_task(
        output_dir=tmp_path,
        slug=bp.slug,
        title=bp.title,
        description=bp.description,
        category=bp.category,
        difficulty=bp.difficulty,
        foundation=CLICK_FOUNDATION,
        base_commit=CLICK_FOUNDATION.base_commit,
        instruction_md=bp.instruction_md,
        solution_patch="diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-x\n+y\n",
        test_filename=bp.test_filename,
        test_code=bp.test_code,
        fail_to_pass=bp.test_node_ids,
        pass_to_pass=["tests/test_basic.py::test_ensure_object"],
        generator_mode="blueprint",
    )

    assert packaged.config_valid, packaged.lint_errors
    assert (packaged.task_dir / "instruction.md").is_file()
    assert (packaged.task_dir / "solution" / "solve.sh").is_file()
    assert (packaged.task_dir / "solution" / "solution.patch").is_file()
    assert (packaged.task_dir / "environment" / "Dockerfile").is_file()
    assert (packaged.task_dir / "tests" / "test.sh").is_file()

    f2p = json.loads((packaged.task_dir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8"))
    p2p = json.loads((packaged.task_dir / "tests" / "pass_to_pass.json").read_text(encoding="utf-8"))
    assert len(f2p) == len(bp.test_node_ids)
    assert p2p == ["tests/test_basic.py::test_ensure_object"]

    toml_text = (packaged.task_dir / "task.toml").read_text(encoding="utf-8")
    parsed = tomllib.loads(toml_text)
    assert parsed["metadata"]["base_commit"] == CLICK_FOUNDATION.base_commit
    assert len(parsed["metadata"]["base_commit"]) == 40
    TaskConfig.model_validate_toml(toml_text)
