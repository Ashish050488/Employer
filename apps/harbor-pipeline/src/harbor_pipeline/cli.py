"""CLI entrypoint for generating, validating, and mutation-testing Track 1 Harbor tasks."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .config import (
    PIPELINE_ROOT,
    DEFAULT_EVIDENCE_DIR,
    DEFAULT_FOUNDATION,
    DEFAULT_TASKS_DIR,
    PYTEST_VERSION,
    SUPPORTED_NETWORK_MODES,
    VERIFIER_NETWORK_MODE,
    to_pipeline_relative,
)
from .blueprints import BLUEPRINTS
from .llm_client import resolve_llm_config
from .mutation import DEFAULT_MAX_MUTANTS_PER_TASK, mutate_tasks
from .repo_manager import ensure_base_repo
from .task_generator import GenerationSummary, generate_tasks
from .validator import docker_available, validate_tasks

# The default run reproduces the full submitted task set: one task per blueprint.
DEFAULT_TASK_COUNT = len(BLUEPRINTS)


def add_generate_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--count", type=int, default=DEFAULT_TASK_COUNT)
    parser.add_argument("--mode", choices=["auto", "llm", "blueprint"], default="auto")
    parser.add_argument(
        "--verifier-network",
        choices=sorted(SUPPORTED_NETWORK_MODES),
        default=VERIFIER_NETWORK_MODE,
        help="Harbor [verifier] network_mode written into task.toml (default: %(default)s).",
    )


def add_validate_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--repeat", type=int, default=2)
    parser.add_argument("--jobs", type=int, default=1, help="Parallel trials (separate worktrees/containers).")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--docker", action="store_true", help="Force Docker Harbor CLI execution.")
    group.add_argument("--local-only", action="store_true", help="Use isolated git worktrees instead of Docker.")


def add_mutate_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--max-mutants", type=int, default=DEFAULT_MAX_MUTANTS_PER_TASK)
    parser.add_argument(
        "--full-grade",
        action="store_true",
        help="Run the full regression suite for every mutant (exact rewards, slower).",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="harbor-pipeline",
        description="Generate and validate Track 1 Harbor 0.25.x tasks for pallets/click.",
    )
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init-base", help="Clone and verify the pinned pallets/click base commit.")

    generate_parser = commands.add_parser("generate", help="Generate diverse Harbor task packages.")
    add_generate_arguments(generate_parser)
    generate_parser.add_argument("--output-dir", type=Path, default=DEFAULT_TASKS_DIR)
    generate_parser.add_argument(
        "--overwrite", action="store_true", help="Regenerate tasks whose slug already exists."
    )

    validate_parser = commands.add_parser("validate", help="Run Harbor lint + nop/oracle verification matrix.")
    validate_parser.add_argument("--tasks-dir", type=Path, default=DEFAULT_TASKS_DIR)
    validate_parser.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE_DIR)
    add_validate_arguments(validate_parser)

    mutate_parser = commands.add_parser("mutate", help="Mutation-test every task's grader.")
    mutate_parser.add_argument("--tasks-dir", type=Path, default=DEFAULT_TASKS_DIR)
    mutate_parser.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE_DIR)
    mutate_parser.add_argument("--jobs", type=int, default=1, help="Tasks mutated in parallel.")
    mutate_parser.add_argument("--task", action="append", dest="tasks", help="Only mutate this slug (repeatable).")
    add_mutate_arguments(mutate_parser)

    run_all_parser = commands.add_parser(
        "run-all", help="End to end: init-base -> generate -> validate -> mutate -> report."
    )
    add_generate_arguments(run_all_parser)
    add_validate_arguments(run_all_parser)
    add_mutate_arguments(run_all_parser)
    run_all_parser.add_argument("--skip-mutate", action="store_true")

    commands.add_parser("status", help="Show environment readiness (Docker, base commit, tasks, LLM key).")
    return parser


def describe_generation(summaries: list[GenerationSummary]) -> list[dict[str, Any]]:
    return [
        {
            "slug": summary.slug,
            "title": summary.title,
            "category": summary.category,
            "mode": summary.mode,
            "task_dir": to_pipeline_relative(summary.task_dir),
            "feature_tests": summary.feature_test_count,
            "attempts": summary.attempts,
            "lint_errors": summary.lint_errors,
        }
        for summary in summaries
    ]


def validation_ok(evidence: dict[str, Any]) -> bool:
    return bool(
        evidence["all_lint_passed"]
        and evidence["all_nop_zero"]
        and evidence["all_oracle_one"]
        and evidence["total_tasks"] > 0
    )


def resolve_docker_choice(args: argparse.Namespace) -> bool | None:
    if args.docker:
        return True
    if args.local_only:
        return False
    return None


def print_json(payload: Any) -> None:
    print(json.dumps(payload, indent=2))


def run_all(args: argparse.Namespace) -> int:
    _, sha = ensure_base_repo(DEFAULT_FOUNDATION)
    print(f"[run-all] 1/5 base repository ready at {sha}", file=sys.stderr)

    summaries = generate_tasks(
        count=args.count, mode=args.mode, foundation=DEFAULT_FOUNDATION,
        output_dir=DEFAULT_TASKS_DIR, overwrite=True, verifier_network_mode=args.verifier_network,
    )
    print(f"[run-all] 2/5 generated {len(summaries)} task(s)", file=sys.stderr)

    evidence = validate_tasks(
        tasks_dir=DEFAULT_TASKS_DIR, foundation=DEFAULT_FOUNDATION, evidence_dir=DEFAULT_EVIDENCE_DIR,
        repeat=args.repeat, use_docker=resolve_docker_choice(args), parallel_jobs=args.jobs,
    )
    print(f"[run-all] 3/5 validation {'passed' if validation_ok(evidence) else 'FAILED'}", file=sys.stderr)

    mutation_report: dict[str, Any] | None = None
    if not args.skip_mutate:
        mutation_report = mutate_tasks(
            tasks_dir=DEFAULT_TASKS_DIR, foundation=DEFAULT_FOUNDATION, evidence_dir=DEFAULT_EVIDENCE_DIR,
            max_mutants=args.max_mutants, full_grade=args.full_grade, parallel_jobs=args.jobs,
        )
        print(f"[run-all] 4/5 mutation kill rate {mutation_report['overall_kill_rate']}", file=sys.stderr)

    print_json({
        "base_commit": sha,
        "generated": describe_generation(summaries),
        "validation": {
            "execution_mode": evidence["execution_mode"],
            "total_tasks": evidence["total_tasks"],
            "all_lint_passed": evidence["all_lint_passed"],
            "all_nop_zero": evidence["all_nop_zero"],
            "all_oracle_one": evidence["all_oracle_one"],
        },
        "mutation": None if mutation_report is None else {
            "overall_kill_rate": mutation_report["overall_kill_rate"],
            "kill_rate_by_task": {task["slug"]: task["kill_rate"] for task in mutation_report["tasks"]},
        },
        "reports": ["evidence/evidence.md", "evidence/mutation-report.md", "evidence/runs.jsonl"],
    })
    print("[run-all] 5/5 reports written to evidence/", file=sys.stderr)
    return 0 if validation_ok(evidence) else 1


def load_environment_file() -> None:
    """Load API keys from the git-ignored `.env` next to the pipeline, if present.

    Variables already set in the shell win, so a key can still be overridden per run.
    """
    from dotenv import load_dotenv

    load_dotenv(PIPELINE_ROOT / ".env", override=False)


def main(argv: list[str] | None = None) -> int:
    load_environment_file()
    args = build_parser().parse_args(argv)

    if args.command == "init-base":
        repo_dir, sha = ensure_base_repo(DEFAULT_FOUNDATION)
        print_json({"repo": DEFAULT_FOUNDATION.repo, "path": to_pipeline_relative(repo_dir), "base_commit": sha})
        return 0

    if args.command == "generate":
        summaries = generate_tasks(
            count=args.count, mode=args.mode, foundation=DEFAULT_FOUNDATION,
            output_dir=args.output_dir, overwrite=args.overwrite,
            verifier_network_mode=args.verifier_network,
        )
        print_json(describe_generation(summaries))
        return 0 if summaries else 1

    if args.command == "validate":
        evidence = validate_tasks(
            tasks_dir=args.tasks_dir, foundation=DEFAULT_FOUNDATION, evidence_dir=args.evidence_dir,
            repeat=args.repeat, use_docker=resolve_docker_choice(args), parallel_jobs=args.jobs,
        )
        print_json({key: value for key, value in evidence.items() if key != "tasks"})
        return 0 if validation_ok(evidence) else 1

    if args.command == "mutate":
        report = mutate_tasks(
            tasks_dir=args.tasks_dir, foundation=DEFAULT_FOUNDATION, evidence_dir=args.evidence_dir,
            max_mutants=args.max_mutants, full_grade=args.full_grade, parallel_jobs=args.jobs,
            only_slugs=set(args.tasks) if args.tasks else None,
        )
        print_json({
            "overall_kill_rate": report["overall_kill_rate"],
            "tasks": {task["slug"]: {"kill_rate": task["kill_rate"], "killed": task["killed"],
                                     "total": task["total_mutants"]} for task in report["tasks"]},
        })
        return 0

    if args.command == "run-all":
        return run_all(args)

    if args.command == "status":
        tasks = sorted(path.name for path in DEFAULT_TASKS_DIR.iterdir() if path.is_dir()) if DEFAULT_TASKS_DIR.exists() else []
        print_json({
            "foundation": DEFAULT_FOUNDATION.repo,
            "base_commit": DEFAULT_FOUNDATION.base_commit,
            "pytest_version": PYTEST_VERSION,
            "docker_available": docker_available(),
            "llm_configured": resolve_llm_config() is not None,
            "generated_tasks": tasks,
        })
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
