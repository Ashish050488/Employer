"""Unit tests for harbor_pipeline: packaging, novelty, grading, LLM loop, mutation, evidence.

No network access is used. Tests that need the cached pallets/click clone are skipped
when it has not been initialised (`python -m harbor_pipeline init-base`).
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

import pytest
from harbor.models.task.config import TaskConfig

from harbor_pipeline import task_grader
from harbor_pipeline.blueprints import BLUEPRINTS
from harbor_pipeline.config import CACHE_DIR, CLICK_FOUNDATION, PYTEST_VERSION, to_pipeline_relative
from harbor_pipeline.evidence import JsonlWriter, iter_jsonl, summarize_validation_run
from harbor_pipeline.llm_client import resolve_llm_config, strip_json_fences
from harbor_pipeline.llm_schemas import FileEdit, ImplementationPayload, TaskProposal
from harbor_pipeline.mutation import (
    added_line_numbers,
    build_mutants,
    generate_hunk_revert_mutants,
    generate_source_mutants,
    parse_unified_diff,
    select_evenly,
)
from harbor_pipeline.novelty import check_task_novelty
from harbor_pipeline.packager import build_dockerfile, normalize_test_filename, package_harbor_task, slug_to_snake
from harbor_pipeline.process_runner import parse_pytest_summary_line, run_streamed
from harbor_pipeline.repo_manager import RegressionCollection, git_diff_including_new_files
from harbor_pipeline.task_generator import (
    CandidateRejected,
    apply_file_edits,
    request_validated,
    verify_candidate,
)
from harbor_pipeline.validator import reward_matches

CLICK_CLONE = CACHE_DIR / "click"
needs_click_clone = pytest.mark.skipif(
    not (CLICK_CLONE / ".git").exists(), reason="pallets/click clone not initialised"
)


def run_git(cwd: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def make_git_repo(root: Path, files: dict[str, str]) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    run_git(root, "init", "-q")
    run_git(root, "config", "user.email", "pipeline@example.com")
    run_git(root, "config", "user.name", "Pipeline Test")
    run_git(root, "config", "core.autocrlf", "false")
    for relative_path, content in files.items():
        target = root / relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
    run_git(root, "add", "-A")
    run_git(root, "commit", "-q", "-m", "base")
    return root


# ---------------------------------------------------------------------------
# Novelty
# ---------------------------------------------------------------------------


def test_novelty_rejects_existing_symbol_and_similar_tasks():
    symbol_result = check_task_novelty(
        slug="click-choice", title="Add Choice type", description="A choice parameter type",
        proposed_symbols=["Choice"], exported_symbols=frozenset({"Choice", "Command"}),
        recent_commits=[], existing_tasks={},
    )
    assert not symbol_result.accepted

    duplicate_result = check_task_novelty(
        slug="click-duration-v2", title="Add Duration type",
        description="Parse human-readable duration strings into timedelta with bounds",
        proposed_symbols=["DurationV2"], exported_symbols={"Command"}, recent_commits=[],
        existing_tasks={
            "click-duration-param-type": "Parse human-readable duration strings into timedelta with bounds and shell completion"
        },
        similarity_threshold=0.4,
    )
    assert not duplicate_result.accepted
    assert "Too similar" in duplicate_result.reason


def test_novelty_rejects_upstream_marker_and_existing_slug_but_accepts_novel_feature():
    marker_result = check_task_novelty(
        slug="click-help-sections", title="Help sections", description="Group options in help output",
        proposed_symbols=[], exported_symbols=set(), recent_commits=[], existing_tasks={},
        upstream_marker_hits={"help_section": ["origin/main"]},
    )
    assert not marker_result.accepted
    assert "origin/main" in marker_result.reason

    slug_result = check_task_novelty(
        slug="click-a", title="Totally new", description="Something new entirely",
        proposed_symbols=[], exported_symbols=set(), recent_commits=[],
        existing_tasks={"click-a": "other text"},
    )
    assert not slug_result.accepted

    novel_result = check_task_novelty(
        slug="click-new", title="Bounded prompt retries", description="Abort prompts after N invalid answers",
        proposed_symbols=[], exported_symbols={"prompt"}, recent_commits=["Fix typo in docs"],
        existing_tasks={"click-other": "Parse durations into timedelta"},
        upstream_marker_hits={"max_attempts": []},
    )
    assert novel_result.accepted


def test_blueprints_are_distinct_and_span_categories():
    slugs = [blueprint.slug for blueprint in BLUEPRINTS]
    categories = {blueprint.category for blueprint in BLUEPRINTS}
    assert len(slugs) == len(set(slugs)) >= 5
    assert len(categories) >= 5
    for blueprint in BLUEPRINTS:
        assert blueprint.novelty_markers, blueprint.slug
        ast.parse(blueprint.test_code)


# ---------------------------------------------------------------------------
# Packaging
# ---------------------------------------------------------------------------


def test_normalize_test_filename_forces_feature_prefix():
    assert slug_to_snake("click-help-option-sections") == "help_option_sections"
    assert normalize_test_filename("click-help-option-sections") == "test_feature_help_option_sections.py"
    assert normalize_test_filename("click-Weird--Slug!") == "test_feature_weird_slug.py"
    assert normalize_test_filename("click-x").startswith(task_grader.FEATURE_TEST_GLOB.split("*")[0])


def package_sample(tmp_path: Path, fail_to_pass: list[str] | None = None):
    blueprint = BLUEPRINTS[0]
    test_filename = normalize_test_filename(blueprint.slug)
    return package_harbor_task(
        output_dir=tmp_path,
        slug=blueprint.slug,
        title=blueprint.title,
        description=blueprint.description,
        category=blueprint.category,
        difficulty=blueprint.difficulty,
        foundation=CLICK_FOUNDATION,
        base_commit=CLICK_FOUNDATION.base_commit,
        instruction_md=blueprint.instruction_md,
        solution_patch="diff --git a/a.py b/a.py\n--- a/a.py\n+++ b/a.py\n@@ -1 +1 @@\n-x\n+y\n",
        test_code=blueprint.test_code,
        fail_to_pass=fail_to_pass or [f"tests/{test_filename}::test_one"],
        pass_to_pass=["tests/test_basic.py::test_ensure_object"],
        generator_mode="blueprint",
        regression=RegressionCollection(
            node_ids=["tests/test_basic.py::test_ensure_object"], excluded={},
            python_version="3.12.0", pytest_version=PYTEST_VERSION, platform_name="linux-x86_64",
        ),
    )


def test_package_harbor_task_passes_task_config_and_harbor_lint(tmp_path: Path):
    packaged = package_sample(tmp_path)
    assert packaged.config_valid, packaged.lint_errors
    task_dir = packaged.task_dir
    for relative_path in [
        "instruction.md", "solution/solve.sh", "solution/solution.patch",
        "environment/Dockerfile", "tests/test.sh", "tests/grade.py",
        f"tests/{normalize_test_filename(BLUEPRINTS[0].slug)}",
    ]:
        assert (task_dir / relative_path).is_file(), relative_path

    toml_text = (task_dir / "task.toml").read_text(encoding="utf-8")
    parsed = tomllib.loads(toml_text)
    assert parsed["metadata"]["base_commit"] == CLICK_FOUNDATION.base_commit
    assert parsed["metadata"]["harbor"]["lint"]["ignore"] == ["shared-verifier"]
    assert parsed["metadata"]["regression"]["count"] == 1
    assert parsed["verifier"]["network_mode"] in {"no-network", "public"}
    config = TaskConfig.model_validate_toml(toml_text)
    assert config.verifier.network_mode is not None

    grade_source = (task_dir / "tests" / "grade.py").read_text(encoding="utf-8")
    assert "def compute_reward" in grade_source


def test_package_rejects_fail_to_pass_outside_normalized_file(tmp_path: Path):
    with pytest.raises(ValueError, match="must live in"):
        package_sample(tmp_path, fail_to_pass=["tests/test_whatever.py::test_one"])


def test_dockerfile_pins_shared_pytest_version_and_fetches_only_base_commit():
    dockerfile = build_dockerfile(CLICK_FOUNDATION, CLICK_FOUNDATION.base_commit)
    assert f'"pytest=={PYTEST_VERSION}"' in dockerfile
    assert f"--depth 1 origin {CLICK_FOUNDATION.base_commit}" in dockerfile
    assert "remote remove origin" in dockerfile
    assert "git clone" not in dockerfile
    requirements = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8-sig")
    assert f"pytest=={PYTEST_VERSION}" in requirements.splitlines()


def test_to_pipeline_relative_strips_absolute_paths(tmp_path: Path):
    from harbor_pipeline.config import PIPELINE_ROOT

    assert to_pipeline_relative(PIPELINE_ROOT / "tasks" / "x") == "tasks/x"
    assert to_pipeline_relative(tmp_path / "outside.txt") == "outside.txt"


# ---------------------------------------------------------------------------
# Patches with new files
# ---------------------------------------------------------------------------


def test_git_diff_includes_new_files_and_applies_on_fresh_checkout(tmp_path: Path):
    repo = make_git_repo(tmp_path / "repo", {"src/pkg/core.py": "VALUE = 1\n"})
    (repo / "src" / "pkg" / "core.py").write_text("VALUE = 2\n", encoding="utf-8", newline="\n")
    (repo / "src" / "pkg" / "extra.py").write_text("def helper():\n    return 42\n", encoding="utf-8", newline="\n")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_feature_x.py").write_text("def test_x():\n    pass\n", encoding="utf-8")

    patch = git_diff_including_new_files(repo, exclude_paths=frozenset({"tests/test_feature_x.py"}))
    assert "new file mode" in patch
    assert "src/pkg/extra.py" in patch
    assert "test_feature_x" not in patch

    fresh = tmp_path / "fresh"
    run_git(tmp_path, "clone", "-q", str(repo), str(fresh))
    patch_file = tmp_path / "solution.patch"
    patch_file.write_text(patch, encoding="utf-8", newline="\n")
    run_git(fresh, "apply", str(patch_file))
    assert (fresh / "src" / "pkg" / "extra.py").read_text(encoding="utf-8").startswith("def helper")


# ---------------------------------------------------------------------------
# Grader
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("regression_passed", "feature_passed", "feature_total", "expected"),
    [
        (True, 4, 4, 1.0),
        (True, 0, 4, 0.0),
        (True, 1, 4, 0.25),
        (True, 2, 3, 0.666667),
        (False, 4, 4, 0.0),
        (False, 2, 4, 0.0),
        (True, 0, 0, 0.0),
    ],
)
def test_compute_reward_matches_specification(regression_passed, feature_passed, feature_total, expected):
    assert task_grader.compute_reward(regression_passed, feature_passed, feature_total) == expected


def test_parse_summary_lines():
    assert task_grader.parse_summary_line("PASSED tests/a.py::test_b[x-y]") == ("PASSED", "tests/a.py::test_b[x-y]")
    assert task_grader.parse_summary_line("FAILED tests/a.py::test_c - AssertionError: boom") == ("FAILED", "tests/a.py::test_c")
    assert task_grader.parse_summary_line("2 passed in 0.1s") is None
    assert parse_pytest_summary_line("SKIPPED [1] tests/a.py:3: reason") is None
    assert parse_pytest_summary_line("ERROR tests/a.py::test_d - fixture") == ("ERROR", "tests/a.py::test_d")


def build_grading_fixture(tmp_path: Path, implementation: str) -> tuple[Path, Path]:
    repo = tmp_path / "repo"
    (repo / "src" / "toy").mkdir(parents=True)
    (repo / "src" / "toy" / "__init__.py").write_text(implementation, encoding="utf-8")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_existing.py").write_text(
        "import toy\n\ndef test_existing():\n    assert toy.base() == 1\n", encoding="utf-8"
    )
    tests_dir = tmp_path / "task_tests"
    tests_dir.mkdir()
    (tests_dir / "test_feature_toy.py").write_text(
        "import toy\n\n"
        "def test_double():\n    assert toy.double(2) == 4\n\n"
        "def test_triple():\n    assert toy.triple(2) == 6\n",
        encoding="utf-8",
    )
    (tests_dir / "fail_to_pass.json").write_text(json.dumps([
        "tests/test_feature_toy.py::test_double", "tests/test_feature_toy.py::test_triple",
    ]), encoding="utf-8")
    (tests_dir / "pass_to_pass.json").write_text(json.dumps(["tests/test_existing.py::test_existing"]), encoding="utf-8")
    return repo, tests_dir


@pytest.mark.parametrize(
    ("implementation", "expected_reward", "expected_regression"),
    [
        ("def base():\n    return 1\n", 0.0, True),
        ("def base():\n    return 1\n\ndef double(x):\n    return x * 2\n", 0.5, True),
        ("def base():\n    return 1\n\ndef double(x):\n    return x * 2\n\ndef triple(x):\n    return x * 3\n", 1.0, True),
        ("def base():\n    return 0\n\ndef double(x):\n    return x * 2\n\ndef triple(x):\n    return x * 3\n", 0.0, False),
    ],
    ids=["nop", "partial", "oracle", "regression-broken"],
)
def test_grade_end_to_end_partial_credit_and_regression_zero(tmp_path, implementation, expected_reward, expected_regression):
    repo, tests_dir = build_grading_fixture(tmp_path, implementation)
    reward_file = tmp_path / "logs" / "reward.txt"
    report = task_grader.grade(repo, tests_dir, reward_file)
    assert report["reward"] == expected_reward
    assert report["regression_passed"] is expected_regression
    assert float(reward_file.read_text(encoding="utf-8")) == expected_reward
    assert (reward_file.parent / "grade_report.json").is_file()
    assert not (repo / "tests" / "test_feature_toy.py").exists(), "copied feature tests must be cleaned up"


def test_reward_expectations():
    assert reward_matches("nop", 0.0)
    assert reward_matches("oracle", 1.0)
    assert not reward_matches("oracle", 0.5)
    assert not reward_matches("nop", None)


# ---------------------------------------------------------------------------
# Streaming subprocess runner
# ---------------------------------------------------------------------------


def test_run_streamed_writes_log_and_keeps_bounded_tail(tmp_path: Path):
    seen: list[str] = []
    result = run_streamed(
        [sys.executable, "-c", "for i in range(200): print(f'line {i}')"],
        cwd=tmp_path, log_path=tmp_path / "logs" / "out.log", tail_lines=5, on_line=seen.append,
    )
    assert result.return_code == 0
    assert result.tail.splitlines() == [f"line {i}" for i in range(195, 200)]
    assert len(seen) == 200
    assert "line 0" in result.log_path.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# LLM schema validation, repair loop helpers, and safe edits
# ---------------------------------------------------------------------------


VALID_PROPOSAL: dict[str, Any] = {
    "slug": "click-option-deprecation-window",
    "title": "Deprecation window for options",
    "category": "parsing",
    "difficulty": "medium",
    "description": "Warn when deprecated options are used before a removal version.",
    "proposed_symbols": [],
    "proposed_parameters": ["removed_in"],
    "target_files": ["src/click/core.py"],
    "instruction_md": "# Deprecation window\n\n" + "Describe the behaviour in detail. " * 10,
}


class ScriptedLLM:
    """Mock LLM that returns queued responses and records every prompt."""

    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.prompts: list[str] = []

    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.4) -> dict[str, Any]:
        self.prompts.append(user_prompt)
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


def test_proposal_schema_rejects_bad_slug_paths_and_leaks():
    TaskProposal.model_validate(VALID_PROPOSAL)
    for field_name, bad_value in [
        ("slug", "Not-Kebab"),
        ("target_files", ["../etc/passwd"]),
        ("target_files", ["docs/index.rst"]),
        ("category", "networking"),
        ("instruction_md", "# x\n" + "mention fail_to_pass " * 20),
    ]:
        with pytest.raises(ValueError):
            TaskProposal.model_validate({**VALID_PROPOSAL, field_name: bad_value})


def test_file_edit_schema_and_implementation_payload_validation():
    assert FileEdit(path="src\\click\\core.py", search="a", replace="b").path == "src/click/core.py"
    FileEdit(path="src/click/new_module.py", replace="X = 1\n", create=True)
    with pytest.raises(ValueError):
        FileEdit(path="src/click/core.py", search="", replace="x")
    with pytest.raises(ValueError):
        FileEdit(path="src/click/new.py", search="a", replace="b", create=True)
    with pytest.raises(ValueError):
        FileEdit(path="/abs/src/click/core.py", search="a", replace="b")
    with pytest.raises(ValueError):
        ImplementationPayload(edits=[{"path": "src/click/core.py", "search": "a", "replace": "b"}],
                              test_code="def test_x(:\n    pass\n" + "#" * 50)


def test_request_validated_retries_with_schema_feedback():
    llm = ScriptedLLM([{"slug": "BAD"}, VALID_PROPOSAL])
    proposal = request_validated(llm, "system", "propose", TaskProposal, temperature=0.5, max_attempts=2)
    assert proposal.slug == VALID_PROPOSAL["slug"]
    assert len(llm.prompts) == 2
    assert "rejected by schema validation" in llm.prompts[1]


def test_request_validated_gives_up_after_bounded_attempts():
    llm = ScriptedLLM([ValueError("not json"), {"slug": "BAD"}])
    with pytest.raises(CandidateRejected, match="TaskProposal"):
        request_validated(llm, "system", "propose", TaskProposal, temperature=0.5, max_attempts=2)


def test_apply_file_edits_creates_new_files_and_requires_unique_search(tmp_path: Path):
    worktree = tmp_path / "worktree"
    (worktree / "src" / "click").mkdir(parents=True)
    core = worktree / "src" / "click" / "core.py"
    core.write_text("A = 1\nB = 1\n", encoding="utf-8")

    apply_file_edits(worktree, [
        FileEdit(path="src/click/core.py", search="A = 1\n", replace="A = 2\n"),
        FileEdit(path="src/click/plugins.py", replace="PLUGINS = []\n", create=True),
    ])
    assert core.read_text(encoding="utf-8") == "A = 2\nB = 1\n"
    assert (worktree / "src" / "click" / "plugins.py").read_text(encoding="utf-8") == "PLUGINS = []\n"

    with pytest.raises(ValueError, match="exactly once"):
        apply_file_edits(worktree, [FileEdit(path="src/click/core.py", search=" = ", replace=" := ")])
    with pytest.raises(ValueError, match="already exists"):
        apply_file_edits(worktree, [FileEdit(path="src/click/plugins.py", replace="x", create=True)])
    with pytest.raises(ValueError, match="does not exist"):
        apply_file_edits(worktree, [FileEdit(path="src/click/missing.py", search="x", replace="y")])


def test_resolve_llm_config_and_fence_stripping(monkeypatch):
    for name in ("GEMINI_API_KEY", "GEMMA_API_KEYS", "OPENAI_API_KEY", "LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    assert resolve_llm_config() is None
    monkeypatch.setenv("OPENAI_API_KEY", "key-one, key-two")
    config = resolve_llm_config()
    assert config is not None and config.provider == "openai" and config.api_keys == ["key-one", "key-two"]
    assert strip_json_fences('```json\n{"a": 1}\n```') == '{"a": 1}'


@needs_click_clone
def test_verify_candidate_rejects_tests_that_pass_on_base(tmp_path: Path):
    from harbor_pipeline.repo_manager import create_worktree, remove_worktree

    worktree = tmp_path / "worktree"
    create_worktree(CLICK_CLONE, CLICK_FOUNDATION.base_commit, worktree)
    try:
        with pytest.raises(CandidateRejected, match="already pass on the unmodified base"):
            verify_candidate(
                worktree=worktree, slug="click-trivial",
                test_code="import click\n\ndef test_echo_exists():\n    assert click.echo\n",
                apply_solution=lambda path: (path / "src" / "click" / "_extra.py").write_text("X = 1\n"),
                python_executable=sys.executable, logs_dir=tmp_path / "logs",
            )
    finally:
        remove_worktree(CLICK_CLONE, worktree)


@needs_click_clone
def test_llm_generation_repairs_after_pytest_feedback_and_normalizes_filename(tmp_path: Path, monkeypatch):
    """Full LLM path with a mocked model: first attempt fails, repair succeeds."""
    from harbor_pipeline import task_generator
    from harbor_pipeline.repo_manager import CodebaseContext

    context = CodebaseContext(
        repo="pallets/click", base_commit=CLICK_FOUNDATION.base_commit,
        source_files=["src/click/utils.py"], exported_symbols=frozenset({"echo"}),
        recent_commits=[], upstream_refs_checked=[],
        regression=RegressionCollection(
            node_ids=["tests/test_basic.py::test_basic_functionality"], excluded={},
            python_version="3", pytest_version=PYTEST_VERSION, platform_name="test",
        ),
    )
    new_module = "def shout(text: str) -> str:\n    return text.upper() + '!'\n"
    test_code = "from click.shouting import shout\n\n\ndef test_shout():\n    assert shout('hi') == 'HI!'\n"
    broken_attempt = {
        "edits": [{"path": "src/click/shouting.py", "replace": new_module.replace(" + '!'", ""), "create": True}],
        "test_code": test_code,
        "test_filename": "wrong_name.py",
    }
    fixed_attempt = {
        "edits": [{"path": "src/click/shouting.py", "replace": new_module, "create": True}],
        "test_code": test_code,
        "test_filename": "also_wrong.py",
    }
    proposal = {**VALID_PROPOSAL, "slug": "click-shout-helper", "proposed_parameters": [],
                "target_files": ["src/click/utils.py"]}
    llm = ScriptedLLM([proposal, broken_attempt, fixed_attempt])
    writer = JsonlWriter(tmp_path / "generation.jsonl")
    monkeypatch.setattr(task_generator, "upstream_marker_hits", lambda *args, **kwargs: {})

    summary = task_generator.generate_with_llm(
        llm=llm, repo_dir=CLICK_CLONE, context=context, foundation=CLICK_FOUNDATION,
        output_dir=tmp_path / "tasks", existing_tasks={}, python_executable=sys.executable,
        logs_dir=tmp_path / "logs", generation_log=writer, run_id="test-run",
        verifier_network_mode="no-network", max_repair_attempts=2,
    )

    assert summary.mode == "llm"
    assert summary.attempts == 2 and len(summary.repairs) == 1
    assert "REJECTED" in llm.prompts[2], "repair prompt must carry verifier feedback"
    tests_dir = summary.task_dir / "tests"
    assert (tests_dir / "test_feature_shout_helper.py").is_file()
    assert not (tests_dir / "wrong_name.py").exists()
    fail_to_pass = json.loads((tests_dir / "fail_to_pass.json").read_text(encoding="utf-8"))
    assert fail_to_pass == ["tests/test_feature_shout_helper.py::test_shout"]
    patch = (summary.task_dir / "solution" / "solution.patch").read_text(encoding="utf-8")
    assert "new file mode" in patch and "src/click/shouting.py" in patch
    attempts = [record for record in iter_jsonl(writer.path) if record["kind"] == "llm_attempt"]
    assert [record["accepted"] for record in attempts] == [False, True]


# ---------------------------------------------------------------------------
# Mutation testing
# ---------------------------------------------------------------------------


SAMPLE_PATCH = """diff --git a/src/pkg/core.py b/src/pkg/core.py
index 111..222 100644
--- a/src/pkg/core.py
+++ b/src/pkg/core.py
@@ -1,3 +1,9 @@
 import os
+
+
+def check(value, limit):
+    if value > limit:
+        raise ValueError("too big")
+    return value == limit and True


@@ -10,2 +16,3 @@ def other():
     pass
+    return 1
diff --git a/src/pkg/new.py b/src/pkg/new.py
new file mode 100644
--- /dev/null
+++ b/src/pkg/new.py
@@ -0,0 +1,2 @@
+def created():
+    return "x"
"""


def test_parse_unified_diff_and_added_lines():
    file_patches = parse_unified_diff(SAMPLE_PATCH)
    assert [patch.path for patch in file_patches] == ["src/pkg/core.py", "src/pkg/new.py"]
    assert len(file_patches[0].hunks) == 2
    assert added_line_numbers(file_patches[0]) == {2, 3, 4, 5, 6, 7, 17}
    assert added_line_numbers(file_patches[1]) == {1, 2}


def test_hunk_revert_mutants_drop_exactly_one_hunk():
    mutants = list(generate_hunk_revert_mutants(parse_unified_diff(SAMPLE_PATCH)))
    assert len(mutants) == 3
    first = mutants[0].replacement_patch or ""
    assert "def check" not in first and "return 1" in first and "src/pkg/new.py" in first
    last = mutants[-1].replacement_patch or ""
    assert "src/pkg/new.py" not in last and "def check" in last


def test_source_mutants_cover_every_operator_and_stay_valid():
    source = (
        "def check(value, limit):\n"
        "    if value > limit:\n"
        "        raise ValueError('too big')\n"
        "    return value == limit and True\n"
    )
    mutants = list(generate_source_mutants("src/pkg/core.py", source, {1, 2, 3, 4}))
    operators = {mutant.operator for mutant in mutants}
    assert operators == {"flip-comparison", "delete-raise", "replace-return", "negate-condition", "flip-boolean"}
    for mutant in mutants:
        assert mutant.mutated_source != source
        ast.parse(mutant.mutated_source or "")
    assert any("(value <= limit)" in (mutant.mutated_source or "") for mutant in mutants)
    assert any("        pass\n" in (mutant.mutated_source or "") for mutant in mutants)
    assert not list(generate_source_mutants("src/pkg/core.py", source, {99})), "only added lines are mutated"


def test_build_mutants_limits_and_select_evenly():
    patched = {"src/pkg/core.py": "import os\n\n\ndef check(value, limit):\n    if value > limit:\n"
               "        raise ValueError('too big')\n    return value == limit and True\n"}
    mutants = build_mutants(SAMPLE_PATCH, patched, max_mutants=5)
    assert len(mutants) == 5
    assert [mutant.operator for mutant in mutants[:3]] == ["revert-hunk"] * 3
    assert select_evenly(list(range(10)), 3) == [0, 3, 6]  # type: ignore[arg-type]


# ---------------------------------------------------------------------------
# JSONL evidence
# ---------------------------------------------------------------------------


def test_jsonl_writer_streams_and_summary_is_rebuilt(tmp_path: Path):
    path = tmp_path / "runs.jsonl"
    writer = JsonlWriter(path)
    writer.append({"kind": "run_start", "run_id": "r1", "started_at": "t", "execution_mode": "local-worktree",
                   "foundation_repo": "pallets/click", "base_commit": "c" * 40, "repeat_trials": 1})
    writer.append({"kind": "task_lint", "run_id": "r1", "slug": "click-a", "category": "types", "lint_errors": []})
    base_trial = {"kind": "trial", "run_id": "r1", "slug": "click-a", "trial_index": 1, "regression_passed": True,
                  "regression_count": 10, "feature_total": 2, "mode": "local-worktree", "duration_seconds": 1.5}
    writer.append({**base_trial, "agent": "nop", "reward": 0.0, "feature_passed": 0, "passed_expectation": True})
    writer.append({**base_trial, "agent": "oracle", "reward": 0.5, "feature_passed": 1, "passed_expectation": False})
    writer.append({"kind": "trial", "run_id": "other-run", "slug": "click-b", "agent": "nop"})
    with path.open("a", encoding="utf-8") as file_handle:
        file_handle.write('{"kind": "trial", "truncated')

    assert len(list(iter_jsonl(path))) == 5
    summary = summarize_validation_run(path, "r1")
    assert summary["total_tasks"] == 1
    task = summary["tasks"][0]
    assert task["repeatable_nop_zero"] is True and task["repeatable_oracle_one"] is False
    assert summary["all_oracle_one"] is False
    assert len(summary["failed_trials"]) == 1
    assert summary["total_trial_seconds"] == 3.0


def test_worktree_paths_are_unique_per_process(tmp_path: Path):
    """The CLI and the factory service share one click clone; their scratch
    worktrees must never collide (two runs once crashed on `git worktree add`)."""
    import subprocess
    import sys

    from harbor_pipeline.repo_manager import build_worktree_path

    repo_dir = tmp_path / "click"
    this_process_path = build_worktree_path(repo_dir, "verify-task-oracle-1")
    assert this_process_path.parent == tmp_path
    assert this_process_path.name.startswith("verify-task-oracle-1-")
    assert build_worktree_path(repo_dir, "verify-task-oracle-1") == this_process_path

    other_process_name = subprocess.run(
        [
            sys.executable,
            "-c",
            "from pathlib import Path; from harbor_pipeline.repo_manager import build_worktree_path;"
            f"print(build_worktree_path(Path({str(repo_dir)!r}), 'verify-task-oracle-1').name)",
        ],
        capture_output=True,
        text=True,
        check=True,
        env={**__import__("os").environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
    ).stdout.strip()
    assert other_process_name != this_process_path.name


def test_regression_ids_collected_on_windows_must_exist_on_linux():
    """Task containers run Linux. Windows-path parametrized ids do not exist there (pytest exits 4
    and every reward becomes 0.0); Windows-only tests merely skip there."""
    from harbor_pipeline.repo_manager import is_portable_to_task_platform

    # Raw strings hold the node ids exactly as pytest prints them: it escapes a literal backslash
    # in a parameter as two backslashes, while ANSI escapes keep a single one.
    windows_path_id = r"tests/test_utils/test__detect_program_name.py::test_detect_program_name[example\\__main__.py-example-python -m example]"
    windows_only_id = "tests/test_termui.py::test_getchar_windows[True-h]"
    portable_id = "tests/test_options.py::test_envvar_string_flag_value[ bar - bar - bar ]"
    escaped_newline_id = r"tests/test_options.py::test_dual_options_custom_type_sentinel_flag_value[args5-x\\n-EnumSentinel.FALSY_SENTINEL]"
    ansi_id = r"tests/test_compat.py::test_strip_ansi_mixed_content[\x1b[31mred\x1b[0m]"

    assert not is_portable_to_task_platform(windows_path_id, "windows")
    assert not is_portable_to_task_platform(windows_only_id, "windows")
    assert is_portable_to_task_platform(portable_id, "windows")
    assert is_portable_to_task_platform(escaped_newline_id, "windows")
    assert is_portable_to_task_platform(ansi_id, "windows")
    # Collected on Linux itself, nothing is filtered.
    assert is_portable_to_task_platform(windows_path_id, "linux")
    assert is_portable_to_task_platform(windows_only_id, "linux")
