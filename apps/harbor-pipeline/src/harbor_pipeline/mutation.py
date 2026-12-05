"""Mutation testing: prove each task's tests reject deliberately broken solutions.

For every task the reference solution is applied and then broken in one place at a
time. A mutant is *killed* when the task's grader gives it a reward below 1.0.

Operators
---------
* ``revert-hunk``: drop one hunk of the solution patch (partial implementation).
* ``flip-comparison``: ``<`` <-> ``>=``, ``==`` <-> ``!=``, ``in`` <-> ``not in`` ...
* ``replace-return``: ``return <expr>`` -> ``return None``.
* ``delete-raise``: ``raise ...`` -> ``pass``.
* ``negate-condition``: ``if c:`` / ``while c:`` / ``x if c else y`` -> ``not (c)``.
* ``flip-boolean``: ``True`` <-> ``False``; ``and`` <-> ``or``.

Source operators only touch lines *added* by the solution patch.
"""

from __future__ import annotations

import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from . import task_grader
from .config import (
    DEFAULT_EVIDENCE_DIR,
    DEFAULT_FOUNDATION,
    DEFAULT_LOGS_DIR,
    DEFAULT_TASKS_DIR,
    FoundationConfig,
    to_pipeline_relative,
)
from .evidence import JsonlWriter, new_run_id, utc_now
from .repo_manager import build_worktree_path, create_worktree, ensure_base_repo, remove_worktree
from .validator import TaskPackage, iter_task_packages

MUTATION_STREAM_FILENAME = "mutation.jsonl"
DEFAULT_MAX_MUTANTS_PER_TASK = 40
HUNK_HEADER_PATTERN = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")

COMPARISON_FLIPS: dict[type[ast.cmpop], type[ast.cmpop]] = {
    ast.Lt: ast.GtE,
    ast.GtE: ast.Lt,
    ast.Gt: ast.LtE,
    ast.LtE: ast.Gt,
    ast.Eq: ast.NotEq,
    ast.NotEq: ast.Eq,
    ast.In: ast.NotIn,
    ast.NotIn: ast.In,
    ast.Is: ast.IsNot,
    ast.IsNot: ast.Is,
}


# ---------------------------------------------------------------------------
# Patch parsing
# ---------------------------------------------------------------------------


@dataclass
class FilePatch:
    """One ``diff --git`` section: header lines plus its hunks."""

    path: str
    header: list[str]
    hunks: list[list[str]] = field(default_factory=list)

    def render(self, skip_hunk_index: int | None = None) -> str:
        lines = list(self.header)
        for index, hunk in enumerate(self.hunks):
            if index != skip_hunk_index:
                lines.extend(hunk)
        return "\n".join(lines) + "\n"


def parse_unified_diff(patch_text: str) -> list[FilePatch]:
    """Split a ``git diff`` into file sections and hunks."""
    file_patches: list[FilePatch] = []
    current: FilePatch | None = None
    for line in patch_text.splitlines():
        if line.startswith("diff --git "):
            path = line.split(" b/", 1)[1] if " b/" in line else line.split()[-1]
            current = FilePatch(path=path, header=[line])
            file_patches.append(current)
        elif current is None:
            continue
        elif line.startswith("@@"):
            current.hunks.append([line])
        elif current.hunks:
            current.hunks[-1].append(line)
        else:
            current.header.append(line)
    return file_patches


def added_line_numbers(file_patch: FilePatch) -> set[int]:
    """Line numbers (1-based, in the patched file) of lines the patch adds."""
    added: set[int] = set()
    for hunk in file_patch.hunks:
        match = HUNK_HEADER_PATTERN.match(hunk[0])
        if match is None:
            continue
        new_line_number = int(match.group(1))
        for line in hunk[1:]:
            if line.startswith("+"):
                added.add(new_line_number)
                new_line_number += 1
            elif line.startswith("-"):
                continue
            elif line.startswith("\\"):
                continue
            else:
                new_line_number += 1
    return added


# ---------------------------------------------------------------------------
# Mutant generation
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Mutant:
    """A single deliberate break of the reference solution."""

    mutant_id: str
    operator: str
    description: str
    file_path: str
    line: int | None
    mutated_source: str | None = None
    replacement_patch: str | None = None


def generate_hunk_revert_mutants(file_patches: list[FilePatch]) -> Iterator[Mutant]:
    """Yield one mutant per hunk: the solution patch without that hunk."""
    for file_index, file_patch in enumerate(file_patches):
        for hunk_index, hunk in enumerate(file_patch.hunks):
            sections: list[str] = []
            for other_index, other in enumerate(file_patches):
                if other_index != file_index:
                    sections.append(other.render())
                elif len(other.hunks) > 1:
                    sections.append(other.render(skip_hunk_index=hunk_index))
            if not sections:
                continue
            match = HUNK_HEADER_PATTERN.match(hunk[0])
            yield Mutant(
                mutant_id=f"revert-hunk:{file_patch.path}:{hunk_index}",
                operator="revert-hunk",
                description=f"Drop hunk {hunk_index + 1}/{len(file_patch.hunks)} of {file_patch.path}",
                file_path=file_patch.path,
                line=int(match.group(1)) if match else None,
                replacement_patch="".join(sections),
            )


class SourceText:
    """Maps AST (line, UTF-8 byte column) positions to string offsets."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.lines = source.splitlines(keepends=True)
        self.line_starts: list[int] = []
        offset = 0
        for line in self.lines:
            self.line_starts.append(offset)
            offset += len(line)

    def offset(self, line_number: int, byte_column: int) -> int:
        line_text = self.lines[line_number - 1]
        character_column = len(line_text.encode("utf-8")[:byte_column].decode("utf-8", errors="ignore"))
        return self.line_starts[line_number - 1] + character_column

    def replace_node(self, node: ast.AST, replacement: str) -> str:
        start = self.offset(node.lineno, node.col_offset)  # type: ignore[attr-defined]
        end = self.offset(node.end_lineno, node.end_col_offset)  # type: ignore[attr-defined]
        return self.source[:start] + replacement + self.source[end:]

    def segment(self, node: ast.AST) -> str:
        start = self.offset(node.lineno, node.col_offset)  # type: ignore[attr-defined]
        end = self.offset(node.end_lineno, node.end_col_offset)  # type: ignore[attr-defined]
        return self.source[start:end]


SourceMutation = tuple[str, str, ast.AST, str]  # (operator, description, node, replacement)


def iter_source_mutations(tree: ast.AST, text: SourceText, target_lines: set[int]) -> Iterator[SourceMutation]:
    """Yield candidate mutations for AST nodes that start on an added line."""
    for node in ast.walk(tree):
        line_number = getattr(node, "lineno", None)
        if line_number is None or line_number not in target_lines:
            continue
        if isinstance(node, ast.Compare) and len(node.ops) == 1 and type(node.ops[0]) in COMPARISON_FLIPS:
            flipped = ast.Compare(
                left=node.left,
                ops=[COMPARISON_FLIPS[type(node.ops[0])]()],
                comparators=node.comparators,
            )
            replacement = f"({ast.unparse(flipped)})"
            yield "flip-comparison", f"{text.segment(node)} -> {replacement}", node, replacement
        elif isinstance(node, ast.Return) and node.value is not None and not (
            isinstance(node.value, ast.Constant) and node.value.value is None
        ):
            yield "replace-return", f"{text.segment(node)[:60]} -> return None", node, "return None"
        elif isinstance(node, ast.Raise):
            yield "delete-raise", f"{text.segment(node)[:60]} -> pass", node, "pass"
        elif isinstance(node, (ast.If, ast.While, ast.IfExp)):
            condition = node.test
            replacement = f"not ({text.segment(condition)})"
            yield "negate-condition", f"condition {text.segment(condition)[:60]!r} negated", condition, replacement
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            replacement = "False" if node.value else "True"
            yield "flip-boolean", f"{node.value} -> {replacement}", node, replacement
        elif isinstance(node, ast.BoolOp):
            new_operator = " or " if isinstance(node.op, ast.And) else " and "
            replacement = "(" + new_operator.join(text.segment(value) for value in node.values) + ")"
            yield "flip-boolean", f"{type(node.op).__name__.lower()} -> {new_operator.strip()}", node, replacement


def generate_source_mutants(file_path: str, patched_source: str, target_lines: set[int]) -> Iterator[Mutant]:
    """Yield syntactically valid single-point mutants of ``patched_source``."""
    try:
        tree = ast.parse(patched_source)
    except SyntaxError:
        return
    text = SourceText(patched_source)
    seen_hashes: set[str] = set()
    for operator, description, node, replacement in iter_source_mutations(tree, text, target_lines):
        mutated = text.replace_node(node, replacement)
        if mutated == patched_source:
            continue
        try:
            ast.parse(mutated)
        except SyntaxError:
            continue
        digest = hashlib.sha1(mutated.encode("utf-8")).hexdigest()
        if digest in seen_hashes:
            continue
        seen_hashes.add(digest)
        line_number = getattr(node, "lineno", None)
        yield Mutant(
            mutant_id=f"{operator}:{file_path}:{line_number}:{digest[:8]}",
            operator=operator,
            description=description,
            file_path=file_path,
            line=line_number,
            mutated_source=mutated,
        )


def select_evenly(items: list[Mutant], limit: int) -> list[Mutant]:
    """Deterministically keep ``limit`` items spread across the list."""
    if limit <= 0 or len(items) <= limit:
        return items
    step = len(items) / limit
    return [items[int(index * step)] for index in range(limit)]


def build_mutants(patch_text: str, patched_sources: dict[str, str], max_mutants: int) -> list[Mutant]:
    """All mutants for one task: hunk reverts first, then source operators."""
    file_patches = parse_unified_diff(patch_text)
    hunk_mutants = list(generate_hunk_revert_mutants(file_patches))
    source_mutants: list[Mutant] = []
    for file_patch in file_patches:
        if not file_patch.path.endswith(".py") or file_patch.path not in patched_sources:
            continue
        source_mutants.extend(
            generate_source_mutants(file_patch.path, patched_sources[file_patch.path], added_line_numbers(file_patch))
        )
    remaining = max(0, max_mutants - len(hunk_mutants))
    return hunk_mutants + select_evenly(source_mutants, remaining)


# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------


@dataclass
class MutantResult:
    mutant_id: str
    operator: str
    description: str
    file_path: str
    line: int | None
    status: str  # killed | survived | invalid
    killed_by: str | None
    reward: float | None
    feature_passed: int | None
    feature_total: int | None
    regression_passed: bool | None
    duration_seconds: float


def git(worktree: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], cwd=str(worktree), capture_output=True, text=True, check=check)


def reset_worktree(worktree: Path) -> None:
    git(worktree, "reset", "-q", "--hard")
    git(worktree, "clean", "-fdq")


def grade_mutant(
    worktree: Path,
    package: TaskPackage,
    logs_dir: Path,
    label: str,
    full_grade: bool,
) -> tuple[float | None, int, int, bool | None, str | None]:
    """Grade the worktree. Returns (reward, feature_passed, feature_total, regression_passed, killed_by).

    Feature tests run first. Unless ``full_grade`` is set, the regression suite is
    skipped once a feature test fails: the mutant is already killed, and the exact
    reward is then reported as ``None``.
    """
    tests_dir = package.task_dir / "tests"
    fail_to_pass: list[str] = json.loads((tests_dir / "fail_to_pass.json").read_text(encoding="utf-8"))
    pass_to_pass: list[str] = json.loads((tests_dir / "pass_to_pass.json").read_text(encoding="utf-8"))
    for test_file in tests_dir.glob(task_grader.FEATURE_TEST_GLOB):
        shutil.copy2(test_file, worktree / "tests" / test_file.name)

    _, passed_ids, _, _ = task_grader.run_pytest(worktree, fail_to_pass, logs_dir / f"{label}-feature.log")
    feature_passed = sum(1 for node_id in fail_to_pass if node_id in passed_ids)
    feature_total = len(fail_to_pass)
    features_all_pass = feature_passed == feature_total
    if not features_all_pass and not full_grade:
        return None, feature_passed, feature_total, None, "feature-tests"

    return_code, regression_ids, _, _ = task_grader.run_pytest(
        worktree, pass_to_pass, logs_dir / f"{label}-regression.log"
    )
    regression_passed = return_code == 0 and all(node_id in regression_ids for node_id in pass_to_pass)
    reward = task_grader.compute_reward(regression_passed, feature_passed, feature_total)
    killed_by = None
    if not features_all_pass:
        killed_by = "feature-tests"
    elif not regression_passed:
        killed_by = "regression-tests"
    return reward, feature_passed, feature_total, regression_passed, killed_by


def patched_sources_for(worktree: Path, patch_text: str) -> dict[str, str]:
    sources: dict[str, str] = {}
    for file_patch in parse_unified_diff(patch_text):
        candidate = worktree / file_patch.path
        if candidate.is_file():
            sources[file_patch.path] = candidate.read_text(encoding="utf-8")
    return sources


def mutate_task(
    *,
    repo_dir: Path,
    package: TaskPackage,
    logs_dir: Path,
    max_mutants: int,
    full_grade: bool,
    on_result: Callable[[MutantResult], None],
) -> dict[str, Any]:
    """Run every mutant of one task in a dedicated worktree."""

    patch_path = (package.task_dir / "solution" / "solution.patch").resolve()
    patch_text = patch_path.read_text(encoding="utf-8")
    worktree = build_worktree_path(repo_dir, f"mutate-{package.slug}")
    create_worktree(repo_dir, package.base_commit, worktree)
    results: list[MutantResult] = []
    try:
        git(worktree, "apply", str(patch_path))
        mutants = build_mutants(patch_text, patched_sources_for(worktree, patch_text), max_mutants)

        for index, mutant in enumerate(mutants, start=1):
            started_at = time.monotonic()
            reset_worktree(worktree)
            if mutant.replacement_patch is not None:
                mutant_patch = logs_dir / f"mutant-{index}.patch"
                mutant_patch.parent.mkdir(parents=True, exist_ok=True)
                mutant_patch.write_text(mutant.replacement_patch, encoding="utf-8", newline="\n")
                applied = git(worktree, "apply", str(mutant_patch.resolve()), check=False)
                if applied.returncode != 0:
                    result = MutantResult(
                        mutant.mutant_id, mutant.operator, mutant.description, mutant.file_path, mutant.line,
                        "invalid", None, None, None, None, None, round(time.monotonic() - started_at, 3),
                    )
                    results.append(result)
                    on_result(result)
                    continue
            else:
                git(worktree, "apply", str(patch_path))
                (worktree / mutant.file_path).write_text(mutant.mutated_source or "", encoding="utf-8", newline="\n")

            reward, feature_passed, feature_total, regression_passed, killed_by = grade_mutant(
                worktree, package, logs_dir, f"mutant-{index}", full_grade
            )
            result = MutantResult(
                mutant_id=mutant.mutant_id,
                operator=mutant.operator,
                description=mutant.description,
                file_path=mutant.file_path,
                line=mutant.line,
                status="killed" if killed_by else "survived",
                killed_by=killed_by,
                reward=reward,
                feature_passed=feature_passed,
                feature_total=feature_total,
                regression_passed=regression_passed,
                duration_seconds=round(time.monotonic() - started_at, 3),
            )
            results.append(result)
            on_result(result)
    finally:
        remove_worktree(repo_dir, worktree)

    return summarize_task_mutations(package, results)


def summarize_task_mutations(package: TaskPackage, results: list[MutantResult]) -> dict[str, Any]:
    valid = [result for result in results if result.status != "invalid"]
    killed = [result for result in valid if result.status == "killed"]
    survived = [result for result in valid if result.status == "survived"]
    by_operator: dict[str, dict[str, int]] = {}
    for result in valid:
        counts = by_operator.setdefault(result.operator, {"total": 0, "killed": 0})
        counts["total"] += 1
        counts["killed"] += int(result.status == "killed")
    return {
        "slug": package.slug,
        "category": package.metadata.get("category", "unknown"),
        "task_dir": to_pipeline_relative(package.task_dir),
        "total_mutants": len(valid),
        "killed": len(killed),
        "survived": len(survived),
        "invalid": len(results) - len(valid),
        "kill_rate": round(len(killed) / len(valid), 4) if valid else None,
        "by_operator": by_operator,
        "survivors": [asdict(result) for result in survived],
    }


def render_mutation_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Mutation Testing Report",
        "",
        "Each mutant applies the reference solution and then breaks it in one place. A mutant is",
        "**killed** when the task's grader gives it a reward below 1.0 (any feature test fails, or",
        "any regression test fails). Surviving mutants are listed honestly below; most are",
        "equivalent mutants (the change does not alter observable behaviour) or gaps in the tests.",
        "",
        f"- **Run ID**: `{report['run_id']}`",
        f"- **Max mutants per task**: `{report['max_mutants_per_task']}`",
        f"- **Grading**: `{'full grader for every mutant' if report['full_grade'] else 'feature tests first; regression suite only when all feature tests pass'}`",
        f"- **Overall kill rate**: `{report['overall_kill_rate']}` ({report['total_killed']}/{report['total_mutants']})",
        "",
        "| Task | Category | Mutants | Killed | Survived | Invalid | Kill rate |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for task in report["tasks"]:
        lines.append(
            f"| `{task['slug']}` | `{task['category']}` | {task['total_mutants']} | {task['killed']} | "
            f"{task['survived']} | {task['invalid']} | {task['kill_rate']} |"
        )
    lines += ["", "## Kill rate by operator", "", "| Operator | Killed / Total |", "| --- | --- |"]
    totals: dict[str, list[int]] = {}
    for task in report["tasks"]:
        for operator, counts in task["by_operator"].items():
            bucket = totals.setdefault(operator, [0, 0])
            bucket[0] += counts["killed"]
            bucket[1] += counts["total"]
    for operator in sorted(totals):
        killed_count, total_count = totals[operator]
        lines.append(f"| `{operator}` | {killed_count} / {total_count} |")
    lines += ["", "## Surviving mutants", ""]
    any_survivor = False
    for task in report["tasks"]:
        for survivor in task["survivors"]:
            any_survivor = True
            lines.append(
                f"- `{task['slug']}` `{survivor['operator']}` at `{survivor['file_path']}:{survivor['line']}`: "
                f"{survivor['description']}"
            )
    if not any_survivor:
        lines.append("None.")
    lines.append("")
    return "\n".join(lines)


def mutate_tasks(
    *,
    tasks_dir: Path = DEFAULT_TASKS_DIR,
    foundation: FoundationConfig = DEFAULT_FOUNDATION,
    evidence_dir: Path = DEFAULT_EVIDENCE_DIR,
    logs_dir: Path = DEFAULT_LOGS_DIR,
    max_mutants: int = DEFAULT_MAX_MUTANTS_PER_TASK,
    full_grade: bool = False,
    parallel_jobs: int = 1,
    only_slugs: set[str] | None = None,
) -> dict[str, Any]:
    """Mutation-test every task, streaming results to ``evidence/mutation.jsonl``."""
    repo_dir, _ = ensure_base_repo(foundation)
    run_id = new_run_id("mutate")
    writer = JsonlWriter(evidence_dir / MUTATION_STREAM_FILENAME)
    packages = [
        package for package in iter_task_packages(tasks_dir, foundation)
        if only_slugs is None or package.slug in only_slugs
    ]

    def run_package(package: TaskPackage) -> dict[str, Any]:
        def on_result(result: MutantResult) -> None:
            writer.append({"kind": "mutant", "run_id": run_id, "slug": package.slug, "at": utc_now(), **asdict(result)})
            print(f"[mutate] {package.slug} {result.operator} line {result.line}: {result.status}", file=sys.stderr)

        return mutate_task(
            repo_dir=repo_dir, package=package, logs_dir=logs_dir / "mutate" / run_id / package.slug,
            max_mutants=max_mutants, full_grade=full_grade, on_result=on_result,
        )

    task_reports: dict[str, dict[str, Any]] = {}
    with ThreadPoolExecutor(max_workers=max(1, parallel_jobs)) as executor:
        futures = {executor.submit(run_package, package): package for package in packages}
        for future in as_completed(futures):
            summary = future.result()
            task_reports[summary["slug"]] = summary
            writer.append({"kind": "task_summary", "run_id": run_id, "at": utc_now(),
                           **{key: value for key, value in summary.items() if key != "survivors"}})

    tasks = [task_reports[slug] for slug in sorted(task_reports)]
    total_mutants = sum(task["total_mutants"] for task in tasks)
    total_killed = sum(task["killed"] for task in tasks)
    report = {
        "run_id": run_id,
        "generated_at": utc_now(),
        "base_commit": foundation.base_commit,
        "max_mutants_per_task": max_mutants,
        "full_grade": full_grade,
        "total_mutants": total_mutants,
        "total_killed": total_killed,
        "overall_kill_rate": round(total_killed / total_mutants, 4) if total_mutants else None,
        "tasks": tasks,
    }
    evidence_dir.mkdir(parents=True, exist_ok=True)
    (evidence_dir / "mutation-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")
    (evidence_dir / "mutation-report.md").write_text(render_mutation_markdown(report), encoding="utf-8", newline="\n")
    return report
