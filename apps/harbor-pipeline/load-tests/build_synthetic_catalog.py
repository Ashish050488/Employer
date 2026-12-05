"""Build a large task catalog for load testing by cloning the real task folders under new slugs.

Usage: python load-tests/build_synthetic_catalog.py --source tasks --target service-data/load-test/tasks --count 600
"""

from __future__ import annotations

import argparse
import os
import shutil
import time
from pathlib import Path

SECONDS_BETWEEN_SYNTHETIC_TASKS = 60


def build_synthetic_catalog(source_directory: Path, target_directory: Path, task_count: int) -> int:
    source_task_directories = sorted(path for path in source_directory.iterdir() if (path / "task.toml").is_file())
    if not source_task_directories:
        raise SystemExit(f"no task folders found in {source_directory}")
    if target_directory.exists():
        shutil.rmtree(target_directory)
    target_directory.mkdir(parents=True)
    now = time.time()
    for task_index in range(task_count):
        source_task_directory = source_task_directories[task_index % len(source_task_directories)]
        slug = f"{source_task_directory.name}-copy-{task_index:04d}"
        target_task_directory = target_directory / slug
        shutil.copytree(source_task_directory, target_task_directory,
                        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        created_at = now - task_index * SECONDS_BETWEEN_SYNTHETIC_TASKS
        os.utime(target_task_directory / "task.toml", (created_at, created_at))
    return task_count


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("tasks"))
    parser.add_argument("--target", type=Path, default=Path("service-data/load-test/tasks"))
    parser.add_argument("--count", type=int, default=600)
    arguments = parser.parse_args()
    created_count = build_synthetic_catalog(arguments.source, arguments.target, arguments.count)
    print(f"created {created_count} synthetic tasks in {arguments.target}")


if __name__ == "__main__":
    main()
