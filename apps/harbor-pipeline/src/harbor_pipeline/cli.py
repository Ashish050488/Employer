"""CLI entrypoint for generating and validating Track 1 Harbor task packages."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import DEFAULT_EVIDENCE_DIR, DEFAULT_FOUNDATION, DEFAULT_TASKS_DIR
from .repo_manager import ensure_base_repo
from .task_generator import generate_tasks
from .validator import docker_available, validate_tasks


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="harbor-pipeline",
        description="Generate and validate Track 1 Harbor 0.25.x tasks for pallets/click.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("init-base", help="Clone and verify the pinned pallets/click base commit.")

    gen = sub.add_parser("generate", help="Generate diverse Harbor task packages.")
    gen.add_argument("--count", type=int, default=3)
    gen.add_argument("--mode", choices=["auto", "llm", "blueprint"], default="auto")
    gen.add_argument("--output-dir", type=Path, default=DEFAULT_TASKS_DIR)

    val = sub.add_parser("validate", help="Run Harbor lint + nop/oracle verification matrix.")
    val.add_argument("--tasks-dir", type=Path, default=DEFAULT_TASKS_DIR)
    val.add_argument("--evidence-dir", type=Path, default=DEFAULT_EVIDENCE_DIR)
    val.add_argument("--repeat", type=int, default=2)
    val.add_argument("--docker", action="store_true", help="Force Docker Harbor CLI execution.")
    val.add_argument("--local-only", action="store_true", help="Use isolated git worktrees instead of Docker.")

    sub.add_parser("status", help="Show environment readiness (Docker, base commit, tasks).")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "init-base":
        repo_dir, sha = ensure_base_repo(DEFAULT_FOUNDATION)
        print(json.dumps({"repo": DEFAULT_FOUNDATION.repo, "path": str(repo_dir), "base_commit": sha}, indent=2))
        return 0

    if args.command == "generate":
        summaries = generate_tasks(
            count=args.count,
            mode=args.mode,
            foundation=DEFAULT_FOUNDATION,
            output_dir=args.output_dir,
        )
        print(
            json.dumps(
                [
                    {
                        "slug": s.slug,
                        "title": s.title,
                        "category": s.category,
                        "mode": s.mode,
                        "task_dir": str(s.task_dir),
                        "lint_errors": s.lint_errors,
                    }
                    for s in summaries
                ],
                indent=2,
            )
        )
        return 0

    if args.command == "validate":
        use_docker = True if args.docker else (False if args.local_only else None)
        evidence = validate_tasks(
            tasks_dir=args.tasks_dir,
            foundation=DEFAULT_FOUNDATION,
            evidence_dir=args.evidence_dir,
            repeat=args.repeat,
            use_docker=use_docker,
        )
        print(json.dumps(evidence, indent=2))
        ok = (
            evidence["all_lint_passed"]
            and evidence["all_nop_zero"]
            and evidence["all_oracle_one"]
            and evidence["total_tasks"] > 0
        )
        return 0 if ok else 1

    if args.command == "status":
        tasks = [p.name for p in sorted(DEFAULT_TASKS_DIR.iterdir()) if p.is_dir()] if DEFAULT_TASKS_DIR.exists() else []
        print(
            json.dumps(
                {
                    "foundation": DEFAULT_FOUNDATION.repo,
                    "base_commit": DEFAULT_FOUNDATION.base_commit,
                    "docker_available": docker_available(),
                    "generated_tasks": tasks,
                },
                indent=2,
            )
        )
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
