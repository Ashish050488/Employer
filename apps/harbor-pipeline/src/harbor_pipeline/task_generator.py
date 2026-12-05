"""Task factory: proposal -> reference solution -> verified tests -> Harbor package.

Two candidate sources share one verification path:

* ``llm``: a model proposes a feature, writes the requirement, the edits, and the
  tests. Responses are validated against pydantic schemas, and failing pytest output
  is fed back to the model for bounded repair attempts.
* ``blueprint``: curated, deterministic feature recipes (used when no model key is
  configured, and as a reproducible baseline).

Every candidate must (1) fail every feature test at ``base_commit``, (2) pass every
feature test with the solution applied, and (3) produce a non-empty patch.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from . import task_grader
from .blueprints import BLUEPRINTS, TaskBlueprint
from .config import (
    DEFAULT_EVIDENCE_DIR,
    DEFAULT_FOUNDATION,
    DEFAULT_LOGS_DIR,
    DEFAULT_TASKS_DIR,
    MAX_LLM_REPAIR_ATTEMPTS,
    MAX_LLM_SCHEMA_ATTEMPTS,
    VERIFIER_NETWORK_MODE,
    FoundationConfig,
    to_pipeline_relative,
)
from .evidence import GENERATION_FILENAME, JsonlWriter, new_run_id, utc_now
from .llm_client import LLMClient, resolve_llm_config
from .llm_schemas import TASK_CATEGORIES, FileEdit, ImplementationPayload, TaskProposal
from .novelty import check_task_novelty, load_existing_task_descriptions
from .packager import normalize_test_filename, package_harbor_task
from .process_runner import parse_pytest_summary_line, run_streamed
from .repo_manager import (
    CodebaseContext,
    build_worktree_path,
    create_worktree,
    ensure_base_repo,
    extract_codebase_context,
    git_diff_including_new_files,
    pytest_environment,
    remove_worktree,
    upstream_contains_text,
)

SchemaModel = TypeVar("SchemaModel", bound=BaseModel)
FEEDBACK_CHARACTER_LIMIT = 6000


class JsonModelClient(Protocol):
    """Anything that turns prompts into a parsed JSON object (real or mocked)."""

    def generate_json(self, system_prompt: str, user_prompt: str, temperature: float = 0.4) -> dict[str, Any]: ...


class CandidateRejected(RuntimeError):
    """A candidate failed verification; ``feedback`` is safe to show the model."""

    def __init__(self, message: str, feedback: str = "") -> None:
        super().__init__(message)
        self.feedback = feedback or message


@dataclass(frozen=True)
class GenerationSummary:
    """Result for a single generated task package."""

    slug: str
    title: str
    category: str
    mode: str
    task_dir: Path
    lint_errors: list[str]
    feature_test_count: int
    attempts: int = 1
    repairs: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class VerifiedCandidate:
    solution_patch: str
    fail_to_pass: list[str]


# ---------------------------------------------------------------------------
# Shared verification
# ---------------------------------------------------------------------------


def run_feature_tests(
    worktree: Path,
    test_rel_path: str,
    python_executable: str,
    log_path: Path,
) -> tuple[int, dict[str, str], str]:
    """Run one test file; return ``(return_code, outcome_by_node_id, tail)``."""
    outcomes: dict[str, str] = {}

    def handle_line(line: str) -> None:
        parsed = parse_pytest_summary_line(line)
        if parsed is not None:
            outcomes[parsed[1]] = parsed[0]

    result = run_streamed(
        [python_executable, "-m", "pytest", "-q", "-rA", "--tb=short", "-p", "no:cacheprovider", test_rel_path],
        cwd=worktree,
        environment=pytest_environment(worktree),
        log_path=log_path,
        on_line=handle_line,
    )
    return result.return_code, outcomes, result.tail


def verify_candidate(
    *,
    worktree: Path,
    slug: str,
    test_code: str,
    apply_solution: Callable[[Path], None],
    python_executable: str,
    logs_dir: Path,
    regression_node_ids: list[str] | None = None,
    attempt_label: str = "attempt-1",
) -> VerifiedCandidate:
    """Fail-on-base / pass-on-solution / no-regression verification for one candidate.

    ``regression_node_ids`` (the task's pass_to_pass list) is run once with the solution
    applied; a solution that breaks any existing upstream test is rejected.
    """
    test_filename = normalize_test_filename(slug)
    test_rel_path = f"tests/{test_filename}"
    test_file = worktree / test_rel_path
    test_file.write_text(test_code.rstrip() + "\n", encoding="utf-8", newline="\n")
    log_dir = logs_dir / "generate" / slug

    _, base_outcomes, _ = run_feature_tests(
        worktree, test_rel_path, python_executable, log_dir / f"{attempt_label}-base.log"
    )
    try:
        apply_solution(worktree)
    except (OSError, ValueError, RuntimeError) as error:
        raise CandidateRejected(f"Could not apply solution edits: {error}") from error

    return_code, solution_outcomes, solution_tail = run_feature_tests(
        worktree, test_rel_path, python_executable, log_dir / f"{attempt_label}-solution.log"
    )
    node_ids = sorted(solution_outcomes)
    if not node_ids:
        raise CandidateRejected(
            f"No tests were collected from {test_rel_path} with the solution applied.",
            feedback=solution_tail,
        )
    failing = [node_id for node_id in node_ids if solution_outcomes[node_id] != "PASSED"]
    if return_code != 0 or failing:
        raise CandidateRejected(
            f"{len(failing)} feature test(s) fail with the solution applied: {failing[:5]}",
            feedback=solution_tail,
        )
    passing_on_base = sorted(
        node_id for node_id in node_ids if base_outcomes.get(node_id) == "PASSED"
    )
    if passing_on_base:
        raise CandidateRejected(
            "These feature tests already pass on the unmodified base commit, so they do "
            f"not test the new behaviour: {passing_on_base}",
        )

    test_file.unlink()
    if regression_node_ids:
        return_code, regression_passed_ids, _, regression_tail = task_grader.run_pytest(
            worktree, regression_node_ids, log_dir / f"{attempt_label}-regression.log"
        )
        broken = sorted(set(regression_node_ids) - regression_passed_ids)
        if return_code != 0 or broken:
            raise CandidateRejected(
                f"The solution breaks {len(broken)} existing upstream test(s): {broken[:10]}",
                feedback=regression_tail,
            )

    patch = git_diff_including_new_files(worktree, exclude_paths=frozenset({test_rel_path}))
    if not patch.strip():
        raise CandidateRejected("The solution produced an empty patch.")
    return VerifiedCandidate(solution_patch=patch, fail_to_pass=node_ids)


def upstream_marker_hits(repo_dir: Path, context: CodebaseContext, markers: list[str]) -> dict[str, list[str]]:
    refs = context.upstream_refs_checked
    return {marker: upstream_contains_text(repo_dir, refs, marker) for marker in markers if marker}


# ---------------------------------------------------------------------------
# Blueprint source
# ---------------------------------------------------------------------------


def generate_from_blueprint(
    *,
    blueprint: TaskBlueprint,
    repo_dir: Path,
    context: CodebaseContext,
    foundation: FoundationConfig,
    output_dir: Path,
    python_executable: str,
    logs_dir: Path,
    verifier_network_mode: str,
) -> GenerationSummary:
    worktree_dir = build_worktree_path(repo_dir, f"worktree-{blueprint.slug}")
    create_worktree(repo_dir, context.base_commit, worktree_dir)
    try:
        verified = verify_candidate(
            worktree=worktree_dir,
            slug=blueprint.slug,
            test_code=blueprint.test_code,
            apply_solution=blueprint.apply_solution,
            python_executable=python_executable,
            logs_dir=logs_dir,
            regression_node_ids=context.regression_tests,
        )
    finally:
        remove_worktree(repo_dir, worktree_dir)

    packaged = package_harbor_task(
        output_dir=output_dir,
        slug=blueprint.slug,
        title=blueprint.title,
        description=blueprint.description,
        category=blueprint.category,
        difficulty=blueprint.difficulty,
        foundation=foundation,
        base_commit=context.base_commit,
        instruction_md=blueprint.instruction_md,
        solution_patch=verified.solution_patch,
        test_code=blueprint.test_code,
        fail_to_pass=verified.fail_to_pass,
        pass_to_pass=context.regression_tests,
        generator_mode="blueprint",
        regression=context.regression,
        upstream_refs_checked=context.upstream_refs_checked,
        verifier_network_mode=verifier_network_mode,
    )
    return GenerationSummary(
        slug=blueprint.slug,
        title=blueprint.title,
        category=blueprint.category,
        mode="blueprint",
        task_dir=packaged.task_dir,
        lint_errors=packaged.lint_errors,
        feature_test_count=len(verified.fail_to_pass),
    )


# ---------------------------------------------------------------------------
# LLM source
# ---------------------------------------------------------------------------


def request_validated(
    llm: JsonModelClient,
    system_prompt: str,
    user_prompt: str,
    schema: type[SchemaModel],
    *,
    temperature: float,
    max_attempts: int = MAX_LLM_SCHEMA_ATTEMPTS,
) -> SchemaModel:
    """Ask for JSON and validate it; on schema errors, re-ask with the errors."""
    prompt = user_prompt
    last_error = ""
    for _ in range(max_attempts):
        try:
            raw = llm.generate_json(system_prompt, prompt, temperature=temperature)
            return schema.model_validate(raw)
        except (ValidationError, ValueError) as error:
            last_error = str(error)[:FEEDBACK_CHARACTER_LIMIT]
            prompt = (
                f"{user_prompt}\n\nYour previous response was rejected by schema validation:\n"
                f"{last_error}\nReturn a corrected JSON object only."
            )
    raise CandidateRejected(f"LLM response failed {schema.__name__} validation: {last_error}")


def apply_file_edits(worktree: Path, edits: list[FileEdit]) -> None:
    """Apply validated search/replace edits; ``create`` edits add new files."""
    worktree_root = worktree.resolve()
    for edit in edits:
        target_file = (worktree / edit.path).resolve()
        if not target_file.is_relative_to(worktree_root):
            raise ValueError(f"Unsafe edit path outside worktree: {edit.path!r}")
        if edit.create:
            if target_file.exists():
                raise ValueError(f"Cannot create {edit.path}: file already exists; use search/replace.")
            target_file.parent.mkdir(parents=True, exist_ok=True)
            target_file.write_text(edit.replace, encoding="utf-8", newline="\n")
            continue
        if not target_file.is_file():
            raise ValueError(f"Cannot edit {edit.path}: file does not exist (set create=true to add it).")
        content = target_file.read_text(encoding="utf-8")
        occurrences = content.count(edit.search)
        if occurrences != 1:
            raise ValueError(
                f"Search block must match exactly once in {edit.path}, matched {occurrences} "
                f"times: {edit.search[:120]!r}"
            )
        target_file.write_text(content.replace(edit.search, edit.replace, 1), encoding="utf-8", newline="\n")


def build_proposal_prompt(context: CodebaseContext, foundation: FoundationConfig, existing_slugs: list[str]) -> str:
    existing_summary = "\n".join(f"- {slug}" for slug in existing_slugs) or "(none yet)"
    return f"""Propose ONE novel feature (new behaviour or a change to existing behaviour, not a bug fix)
that does NOT already exist in {foundation.repo}.
Source files: {", ".join(context.source_files)}
Existing top-level exports: {", ".join(sorted(context.exported_symbols))}
Recent commits: {json.dumps(context.recent_commits[:15])}
Already generated tasks (yours must differ in behaviour, rules, or interactions, not just naming):
{existing_summary}

Return a JSON object with keys:
- "slug": kebab-case identifier starting with "click-"
- "title": short feature title
- "category": one of {list(TASK_CATEGORIES)}
- "difficulty": one of ["easy", "medium", "hard"]
- "description": 1-sentence summary
- "proposed_symbols": new top-level symbol names (may be empty)
- "proposed_parameters": new keyword parameter or attribute names introduced (may be empty)
- "target_files": 1-3 source file paths under src/click/ to modify
- "instruction_md": complete markdown requirement document (API, behaviour, edge cases, error
  handling). Do NOT mention tests, patches, or file names of tests.
The tests must not need network access or real credentials."""


def build_implementation_prompt(proposal: TaskProposal, snippets: dict[str, str]) -> str:
    return f"""Implement this feature and write standalone pytest tests for it.
Requirement:
{proposal.instruction_md}

Relevant file contents:
{json.dumps(snippets)}

Return JSON with:
- "edits": list of {{"path": "src/click/...", "search": "<exact substring that occurs exactly once>", "replace": "<replacement>"}}.
  To add a new module use {{"path": "src/click/<name>.py", "search": "", "replace": "<full file>", "create": true}}.
- "test_code": complete pytest module. Use the `runner` fixture (click.testing.CliRunner) or plain
  `click` imports. Every test must FAIL on the current code and PASS after your edits. No network.
"""


def build_repair_prompt(base_prompt: str, previous: ImplementationPayload, failure: CandidateRejected) -> str:
    return f"""{base_prompt}

Your previous attempt was verified and REJECTED. Edits are always applied to a fresh, unmodified
checkout, so return the COMPLETE corrected set of edits and tests (not a delta).
Rejection reason: {failure}
Verifier output (tail):
{failure.feedback[-FEEDBACK_CHARACTER_LIMIT:]}

Previous response:
{previous.model_dump_json()[:FEEDBACK_CHARACTER_LIMIT]}
"""


def generate_with_llm(
    *,
    llm: JsonModelClient,
    repo_dir: Path,
    context: CodebaseContext,
    foundation: FoundationConfig,
    output_dir: Path,
    existing_tasks: dict[str, str],
    python_executable: str,
    logs_dir: Path,
    generation_log: JsonlWriter,
    run_id: str,
    verifier_network_mode: str,
    max_repair_attempts: int = MAX_LLM_REPAIR_ATTEMPTS,
) -> GenerationSummary:
    system_prompt = (
        "You are designing a realistic, self-contained software engineering benchmark task "
        f"for {foundation.repo} ({foundation.language}) at commit {context.base_commit}. "
        "Respond strictly with one JSON object."
    )
    proposal = request_validated(
        llm, system_prompt, build_proposal_prompt(context, foundation, list(existing_tasks)),
        TaskProposal, temperature=0.7,
    )
    novelty = check_task_novelty(
        slug=proposal.slug,
        title=proposal.title,
        description=proposal.description,
        proposed_symbols=proposal.proposed_symbols,
        exported_symbols=context.exported_symbols,
        recent_commits=context.recent_commits,
        existing_tasks=existing_tasks,
        upstream_marker_hits=upstream_marker_hits(
            repo_dir, context, [*proposal.proposed_symbols, *proposal.proposed_parameters]
        ),
    )
    if not novelty.accepted:
        raise CandidateRejected(f"Proposal {proposal.slug} rejected by novelty guard: {novelty.reason}")

    snippets: dict[str, str] = {}
    for relative_path in proposal.target_files:
        source_path = (repo_dir / relative_path).resolve()
        if source_path.is_file() and source_path.is_relative_to(repo_dir.resolve()):
            snippets[relative_path] = source_path.read_text(encoding="utf-8")[:20000]

    implementation_prompt = build_implementation_prompt(proposal, snippets)
    prompt = implementation_prompt
    repairs: list[str] = []
    verified: VerifiedCandidate | None = None
    payload: ImplementationPayload | None = None
    worktree_dir = build_worktree_path(repo_dir, f"worktree-{proposal.slug}")

    for attempt_number in range(1, max_repair_attempts + 2):
        payload = request_validated(llm, system_prompt, prompt, ImplementationPayload, temperature=0.2)
        create_worktree(repo_dir, context.base_commit, worktree_dir)
        try:
            current_payload = payload
            verified = verify_candidate(
                worktree=worktree_dir,
                slug=proposal.slug,
                test_code=current_payload.test_code,
                apply_solution=lambda worktree: apply_file_edits(worktree, current_payload.edits),
                python_executable=python_executable,
                logs_dir=logs_dir,
                regression_node_ids=context.regression_tests,
                attempt_label=f"attempt-{attempt_number}",
            )
            generation_log.append({
                "kind": "llm_attempt", "run_id": run_id, "slug": proposal.slug,
                "attempt": attempt_number, "accepted": True, "at": utc_now(),
            })
            break
        except CandidateRejected as failure:
            repairs.append(str(failure))
            generation_log.append({
                "kind": "llm_attempt", "run_id": run_id, "slug": proposal.slug,
                "attempt": attempt_number, "accepted": False, "reason": str(failure)[:2000],
                "at": utc_now(),
            })
            prompt = build_repair_prompt(implementation_prompt, payload, failure)
        finally:
            remove_worktree(repo_dir, worktree_dir)

    if verified is None or payload is None:
        raise CandidateRejected(
            f"LLM task {proposal.slug} still failing after {max_repair_attempts} repair attempts: "
            f"{repairs[-1] if repairs else 'unknown error'}"
        )

    packaged = package_harbor_task(
        output_dir=output_dir,
        slug=proposal.slug,
        title=proposal.title,
        description=proposal.description,
        category=proposal.category,
        difficulty=proposal.difficulty,
        foundation=foundation,
        base_commit=context.base_commit,
        instruction_md=proposal.instruction_md,
        solution_patch=verified.solution_patch,
        test_code=payload.test_code,
        fail_to_pass=verified.fail_to_pass,
        pass_to_pass=context.regression_tests,
        generator_mode="llm",
        regression=context.regression,
        upstream_refs_checked=context.upstream_refs_checked,
        verifier_network_mode=verifier_network_mode,
    )
    return GenerationSummary(
        slug=proposal.slug,
        title=proposal.title,
        category=proposal.category,
        mode="llm",
        task_dir=packaged.task_dir,
        lint_errors=packaged.lint_errors,
        feature_test_count=len(verified.fail_to_pass),
        attempts=len(repairs) + 1,
        repairs=repairs,
    )


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------


def iter_blueprint_candidates(
    blueprints: list[TaskBlueprint],
    *,
    repo_dir: Path,
    context: CodebaseContext,
    existing_tasks: dict[str, str],
    generation_log: JsonlWriter,
    run_id: str,
) -> Iterator[TaskBlueprint]:
    """Yield blueprints that pass the novelty guard, logging every decision."""
    for blueprint in blueprints:
        marker_hits = upstream_marker_hits(repo_dir, context, list(blueprint.novelty_markers))
        novelty = check_task_novelty(
            slug=blueprint.slug,
            title=blueprint.title,
            description=blueprint.description,
            proposed_symbols=blueprint.proposed_symbols,
            exported_symbols=context.exported_symbols,
            recent_commits=context.recent_commits,
            existing_tasks=existing_tasks,
            upstream_marker_hits=marker_hits,
        )
        generation_log.append({
            "kind": "novelty_check", "run_id": run_id, "slug": blueprint.slug,
            "accepted": novelty.accepted, "reason": novelty.reason,
            "max_similarity": round(novelty.max_similarity, 3),
            "upstream_refs_checked": context.upstream_refs_checked,
            "markers": {marker: refs for marker, refs in marker_hits.items()},
            "at": utc_now(),
        })
        if novelty.accepted:
            yield blueprint


def generate_tasks(
    *,
    count: int = 6,
    mode: str = "auto",
    foundation: FoundationConfig = DEFAULT_FOUNDATION,
    output_dir: Path = DEFAULT_TASKS_DIR,
    evidence_dir: Path = DEFAULT_EVIDENCE_DIR,
    logs_dir: Path = DEFAULT_LOGS_DIR,
    python_executable: str = sys.executable,
    overwrite: bool = False,
    verifier_network_mode: str = VERIFIER_NETWORK_MODE,
    llm: JsonModelClient | None = None,
) -> list[GenerationSummary]:
    """Generate up to ``count`` distinct, fail-to-pass verified Harbor task packages.

    With ``overwrite`` the factory regenerates tasks whose slug already exists;
    otherwise existing tasks count toward deduplication and are left untouched.
    """
    repo_dir, _ = ensure_base_repo(foundation)
    context = extract_codebase_context(repo_dir, foundation, python_executable, logs_dir)
    existing = {} if overwrite else load_existing_task_descriptions(output_dir)
    run_id = new_run_id("generate")
    generation_log = JsonlWriter(evidence_dir / GENERATION_FILENAME)
    generation_log.append({
        "kind": "generation_start", "run_id": run_id, "mode": mode, "count": count,
        "base_commit": context.base_commit, "regression_count": len(context.regression_tests),
        "regression_platform": context.regression.platform_name, "at": utc_now(),
    })

    if llm is None and mode in ("auto", "llm"):
        llm_config = resolve_llm_config()
        if llm_config is not None:
            llm = LLMClient(llm_config)
    if mode == "llm" and llm is None:
        raise RuntimeError("No LLM API key found. Set GEMINI_API_KEY, GEMMA_API_KEYS, or OPENAI_API_KEY.")

    results: list[GenerationSummary] = []

    def record(summary: GenerationSummary) -> None:
        results.append(summary)
        existing[summary.slug] = (summary.task_dir / "instruction.md").read_text(encoding="utf-8")
        generation_log.append({
            "kind": "task_generated", "run_id": run_id, "slug": summary.slug,
            "mode": summary.mode, "category": summary.category,
            "feature_tests": summary.feature_test_count, "attempts": summary.attempts,
            "repairs": summary.repairs, "lint_errors": summary.lint_errors,
            "task_dir": to_pipeline_relative(summary.task_dir), "at": utc_now(),
        })

    if llm is not None and mode in ("auto", "llm"):
        attempts = 0
        while len(results) < count and attempts < count * 3:
            attempts += 1
            try:
                record(generate_with_llm(
                    llm=llm, repo_dir=repo_dir, context=context, foundation=foundation,
                    output_dir=output_dir, existing_tasks=existing,
                    python_executable=python_executable, logs_dir=logs_dir,
                    generation_log=generation_log, run_id=run_id,
                    verifier_network_mode=verifier_network_mode,
                ))
            except (CandidateRejected, RuntimeError, ValueError) as error:
                generation_log.append({
                    "kind": "candidate_rejected", "run_id": run_id, "source": "llm",
                    "attempt": attempts, "reason": str(error)[:2000], "at": utc_now(),
                })
                print(f"[warn] LLM task attempt {attempts} rejected: {error}", file=sys.stderr)
        if len(results) >= count or mode == "llm":
            return results

    for blueprint in iter_blueprint_candidates(
        BLUEPRINTS, repo_dir=repo_dir, context=context, existing_tasks=existing,
        generation_log=generation_log, run_id=run_id,
    ):
        if len(results) >= count:
            break
        try:
            record(generate_from_blueprint(
                blueprint=blueprint, repo_dir=repo_dir, context=context, foundation=foundation,
                output_dir=output_dir, python_executable=python_executable, logs_dir=logs_dir,
                verifier_network_mode=verifier_network_mode,
            ))
        except CandidateRejected as error:
            generation_log.append({
                "kind": "candidate_rejected", "run_id": run_id, "source": "blueprint",
                "slug": blueprint.slug, "reason": str(error)[:2000], "at": utc_now(),
            })
            print(f"[warn] blueprint {blueprint.slug} rejected: {error}", file=sys.stderr)

    return results
