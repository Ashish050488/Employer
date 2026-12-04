"""End-to-end task specification, reference solution, and test generator."""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .blueprints import BLUEPRINTS, TaskBlueprint
from .config import DEFAULT_FOUNDATION, DEFAULT_TASKS_DIR, FoundationConfig
from .llm_client import LLMClient, resolve_llm_config
from .novelty import check_task_novelty, load_existing_task_descriptions
from .packager import PackagedTask, package_harbor_task
from .repo_manager import (
    CodebaseContext,
    create_worktree,
    ensure_base_repo,
    extract_codebase_context,
    remove_worktree,
)


@dataclass(frozen=True)
class GenerationSummary:
    """Result for a single generated task package."""

    slug: str
    title: str
    category: str
    mode: str
    task_dir: Path
    lint_errors: list[str]
    verified_fail_on_base: bool
    verified_pass_on_solution: bool


def _git_diff(worktree: Path) -> str:
    proc = subprocess.run(
        ["git", "diff"],
        cwd=str(worktree),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout


def _run_pytest_on_file(worktree: Path, test_path: Path, python_exe: str) -> tuple[bool, str]:
    import os

    env = os.environ.copy()
    src_dir = str(worktree / "src")
    env["PYTHONPATH"] = src_dir + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    proc = subprocess.run(
        [python_exe, "-m", "pytest", "-q", "--tb=short", str(test_path)],
        cwd=str(worktree),
        env=env,
        capture_output=True,
        text=True,
    )
    return proc.returncode == 0, (proc.stdout + "\n" + proc.stderr).strip()


def _collect_node_ids_in_file(worktree: Path, test_rel_path: str, python_exe: str) -> list[str]:
    import os

    env = os.environ.copy()
    src_dir = str(worktree / "src")
    env["PYTHONPATH"] = src_dir + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    proc = subprocess.run(
        [python_exe, "-m", "pytest", "--collect-only", "-q", test_rel_path],
        cwd=str(worktree),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    return [
        line.strip()
        for line in proc.stdout.splitlines()
        if "::" in line and not line.strip().startswith(("=", "-", "<"))
    ]


def _generate_from_blueprint(
    *,
    blueprint: TaskBlueprint,
    repo_dir: Path,
    context: CodebaseContext,
    foundation: FoundationConfig,
    output_dir: Path,
    python_exe: str,
) -> GenerationSummary:
    worktree_dir = repo_dir.parent / f"worktree-{blueprint.slug}"
    create_worktree(repo_dir, context.base_commit, worktree_dir)
    try:
        test_file = worktree_dir / "tests" / blueprint.test_filename
        test_file.write_text(blueprint.test_code.rstrip() + "\n", encoding="utf-8")

        base_passed, _ = _run_pytest_on_file(worktree_dir, test_file, python_exe)
        if base_passed:
            raise RuntimeError(
                f"Blueprint {blueprint.slug} unexpectedly passed on base commit {context.base_commit}"
            )

        blueprint.apply_solution(worktree_dir)
        sol_passed, sol_out = _run_pytest_on_file(worktree_dir, test_file, python_exe)
        if not sol_passed:
            raise RuntimeError(
                f"Blueprint {blueprint.slug} failed after applying solution:\n{sol_out}"
            )

        diff = _git_diff(worktree_dir)
        test_file.unlink(missing_ok=True)
    finally:
        remove_worktree(repo_dir, worktree_dir)

    packaged: PackagedTask = package_harbor_task(
        output_dir=output_dir,
        slug=blueprint.slug,
        title=blueprint.title,
        description=blueprint.description,
        category=blueprint.category,
        difficulty=blueprint.difficulty,
        foundation=foundation,
        base_commit=context.base_commit,
        instruction_md=blueprint.instruction_md,
        solution_patch=diff,
        test_filename=blueprint.test_filename,
        test_code=blueprint.test_code,
        fail_to_pass=blueprint.test_node_ids,
        pass_to_pass=context.regression_tests,
        generator_mode="blueprint",
    )
    return GenerationSummary(
        slug=blueprint.slug,
        title=blueprint.title,
        category=blueprint.category,
        mode="blueprint",
        task_dir=packaged.task_dir,
        lint_errors=packaged.lint_errors,
        verified_fail_on_base=not base_passed,
        verified_pass_on_solution=sol_passed,
    )


def _apply_file_edits(worktree: Path, edits: list[dict[str, str]]) -> None:
    for edit in edits:
        rel_path = edit["path"]
        target_file = (worktree / rel_path).resolve()
        if not target_file.is_relative_to(worktree.resolve()):
            raise ValueError(f"Unsafe edit path outside worktree: {rel_path!r}")
        content = target_file.read_text(encoding="utf-8")
        search = edit["search"]
        replace = edit["replace"]
        if search not in content:
            raise ValueError(f"Search block not found in {rel_path}: {search[:80]!r}")
        target_file.write_text(content.replace(search, replace, 1), encoding="utf-8")


def _generate_with_llm(
    *,
    llm: LLMClient,
    repo_dir: Path,
    context: CodebaseContext,
    foundation: FoundationConfig,
    output_dir: Path,
    existing_tasks: list[tuple[str, str]],
    python_exe: str,
) -> GenerationSummary:
    existing_summary = "\n".join(f"- {slug}" for slug, _ in existing_tasks) or "(none yet)"
    system_prompt = (
        "You are designing a realistic, self-contained software engineering benchmark task "
        f"for {foundation.repo} ({foundation.language}) at commit {context.base_commit}. "
        "Respond strictly with JSON."
    )

    proposal_prompt = f"""Propose ONE novel feature that does NOT already exist in {foundation.repo}.
Source files: {", ".join(context.source_files)}
Existing top-level exports: {", ".join(context.exported_symbols)}
Recent commits: {json.dumps(context.recent_commits[:15])}
Already generated task slugs (must be different):
{existing_summary}

Return a JSON object with keys:
- "slug": kebab-case identifier starting with "click-" (e.g. "click-csv-param-type")
- "title": short feature title
- "category": one of ["types", "parsing", "routing", "formatting", "termui", "testing"]
- "difficulty": one of ["easy", "medium", "hard"]
- "description": 1-sentence summary
- "proposed_symbols": list of new top-level symbol names if any
- "target_files": list of 1-3 source file paths under src/click/ to modify
- "instruction_md": complete markdown requirement specification (clear API, behavior, edge cases; NO mention of tests or patch)
"""
    proposal: dict[str, Any] = llm.generate_json(system_prompt, proposal_prompt, temperature=0.7)

    novelty = check_task_novelty(
        slug=proposal["slug"],
        title=proposal["title"],
        description=proposal["description"],
        proposed_symbols=proposal.get("proposed_symbols", []),
        exported_symbols=context.exported_symbols,
        recent_commits=context.recent_commits,
        existing_tasks=existing_tasks,
    )
    if not novelty.accepted:
        raise RuntimeError(f"LLM proposal rejected by novelty guard: {novelty.reason}")

    snippets: dict[str, str] = {}
    for rel in proposal.get("target_files", [])[:3]:
        p = (repo_dir / rel).resolve()
        if p.is_file() and p.is_relative_to(repo_dir.resolve()):
            snippets[rel] = p.read_text(encoding="utf-8")[:12000]

    impl_prompt = f"""Implement this feature for {foundation.repo} and write standalone pytest tests.
Requirement:
{proposal["instruction_md"]}

Relevant file excerpts:
{json.dumps(snippets)}

Return JSON with:
- "edits": list of {{"path": "src/click/...", "search": "<exact substring>", "replace": "<replacement>"}}
- "test_filename": "test_feature_<short_name>.py"
- "test_code": complete pytest module using the `runner` fixture or `click` imports
"""
    impl_payload = llm.generate_json(system_prompt, impl_prompt, temperature=0.2)

    slug = proposal["slug"]
    worktree_dir = repo_dir.parent / f"worktree-{slug}"
    create_worktree(repo_dir, context.base_commit, worktree_dir)
    try:
        test_filename = impl_payload["test_filename"]
        test_code = impl_payload["test_code"]
        test_file = worktree_dir / "tests" / test_filename
        test_file.write_text(test_code.rstrip() + "\n", encoding="utf-8")

        base_passed, _ = _run_pytest_on_file(worktree_dir, test_file, python_exe)
        if base_passed:
            raise RuntimeError(f"Generated tests for {slug} passed on untouched base commit.")

        _apply_file_edits(worktree_dir, impl_payload["edits"])
        sol_passed, sol_out = _run_pytest_on_file(worktree_dir, test_file, python_exe)
        if not sol_passed:
            raise RuntimeError(f"Generated solution for {slug} failed pytest:\n{sol_out}")

        node_ids = _collect_node_ids_in_file(worktree_dir, f"tests/{test_filename}", python_exe)
        diff = _git_diff(worktree_dir)
        test_file.unlink(missing_ok=True)
    finally:
        remove_worktree(repo_dir, worktree_dir)

    packaged = package_harbor_task(
        output_dir=output_dir,
        slug=slug,
        title=proposal["title"],
        description=proposal["description"],
        category=proposal["category"],
        difficulty=proposal["difficulty"],
        foundation=foundation,
        base_commit=context.base_commit,
        instruction_md=proposal["instruction_md"],
        solution_patch=diff,
        test_filename=test_filename,
        test_code=test_code,
        fail_to_pass=node_ids,
        pass_to_pass=context.regression_tests,
        generator_mode="llm",
    )
    return GenerationSummary(
        slug=slug,
        title=proposal["title"],
        category=proposal["category"],
        mode="llm",
        task_dir=packaged.task_dir,
        lint_errors=packaged.lint_errors,
        verified_fail_on_base=not base_passed,
        verified_pass_on_solution=sol_passed,
    )


def generate_tasks(
    *,
    count: int = 3,
    mode: str = "auto",
    foundation: FoundationConfig = DEFAULT_FOUNDATION,
    output_dir: Path = DEFAULT_TASKS_DIR,
    python_exe: str = sys.executable,
) -> list[GenerationSummary]:
    """Generate `count` distinct, fail-to-pass verified Harbor task packages."""
    repo_dir, _ = ensure_base_repo(foundation)
    context = extract_codebase_context(repo_dir, foundation, python_exe)
    existing = load_existing_task_descriptions(output_dir)

    llm_cfg = resolve_llm_config() if mode in ("auto", "llm") else None
    if mode == "llm" and llm_cfg is None:
        raise RuntimeError(
            "No LLM API key found. Set GEMINI_API_KEY, GEMMA_API_KEYS, or OPENAI_API_KEY."
        )

    results: list[GenerationSummary] = []

    if mode == "llm" or (mode == "auto" and llm_cfg is not None):
        assert llm_cfg is not None
        llm = LLMClient(llm_cfg)
        attempts = 0
        while len(results) < count and attempts < count * 3:
            attempts += 1
            try:
                summary = _generate_with_llm(
                    llm=llm,
                    repo_dir=repo_dir,
                    context=context,
                    foundation=foundation,
                    output_dir=output_dir,
                    existing_tasks=existing,
                    python_exe=python_exe,
                )
                results.append(summary)
                existing.append(
                    (summary.slug, (summary.task_dir / "instruction.md").read_text(encoding="utf-8"))
                )
            except Exception as exc:
                print(f"[warn] LLM task attempt {attempts} skipped: {exc}", file=sys.stderr)
        if len(results) >= count or mode == "llm":
            return results

    for blueprint in BLUEPRINTS:
        if len(results) >= count:
            break
        novelty = check_task_novelty(
            slug=blueprint.slug,
            title=blueprint.title,
            description=blueprint.description,
            proposed_symbols=blueprint.proposed_symbols,
            exported_symbols=context.exported_symbols,
            recent_commits=context.recent_commits,
            existing_tasks=existing,
        )
        if not novelty.accepted:
            continue
        summary = _generate_from_blueprint(
            blueprint=blueprint,
            repo_dir=repo_dir,
            context=context,
            foundation=foundation,
            output_dir=output_dir,
            python_exe=python_exe,
        )
        results.append(summary)
        existing.append(
            (summary.slug, (summary.task_dir / "instruction.md").read_text(encoding="utf-8"))
        )

    return results
