"""Git repository management, isolated worktrees, and codebase context extraction."""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .config import CACHE_DIR, FoundationConfig


@dataclass(frozen=True)
class CodebaseContext:
    """Structured snapshot of the target repository at base_commit."""

    repo: str
    base_commit: str
    source_files: list[str]
    exported_symbols: list[str]
    recent_commits: list[str]
    regression_tests: list[str]


def _run_git(args: list[str], cwd: Path) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        check=True,
    )
    return proc.stdout.strip()


def ensure_base_repo(
    foundation: FoundationConfig,
    cache_dir: Path = CACHE_DIR,
    ref: str | None = None,
) -> tuple[Path, str]:
    """Ensure the foundation repository is cloned and checked out at base_commit."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    repo_dir = cache_dir / foundation.slug
    target_ref = ref or foundation.base_commit

    if not (repo_dir / ".git").exists():
        subprocess.run(
            ["git", "clone", foundation.repo_url, str(repo_dir)],
            check=True,
            capture_output=True,
            text=True,
        )

    _run_git(["checkout", "--detach", target_ref], cwd=repo_dir)
    sha = _run_git(["rev-parse", "HEAD"], cwd=repo_dir)
    if len(sha) != 40:
        raise ValueError(f"Expected 40-char commit hash, got {sha!r}")
    return repo_dir, sha


def create_worktree(repo_dir: Path, base_commit: str, worktree_dir: Path) -> Path:
    """Create a clean detached git worktree at base_commit."""
    remove_worktree(repo_dir, worktree_dir)
    worktree_dir.parent.mkdir(parents=True, exist_ok=True)
    _run_git(
        ["worktree", "add", "--detach", str(worktree_dir), base_commit],
        cwd=repo_dir,
    )
    return worktree_dir


def remove_worktree(repo_dir: Path, worktree_dir: Path) -> None:
    """Remove an existing git worktree cleanly if present."""
    if worktree_dir.exists():
        subprocess.run(
            ["git", "worktree", "remove", "--force", str(worktree_dir)],
            cwd=str(repo_dir),
            capture_output=True,
            text=True,
        )
        if worktree_dir.exists():
            shutil.rmtree(worktree_dir, ignore_errors=True)
    subprocess.run(
        ["git", "worktree", "prune"],
        cwd=str(repo_dir),
        capture_output=True,
        text=True,
    )


def collect_pytest_node_ids(repo_dir: Path, python_exe: str) -> list[str]:
    """Collect existing pytest test node IDs that pass at base_commit."""
    env = os.environ.copy()
    env["PYTHONPATH"] = str(repo_dir / "src")
    proc = subprocess.run(
        [
            python_exe,
            "-m",
            "pytest",
            "-v",
            "--tb=no",
            "-k",
            "not pager and not editor and not launch",
        ],
        cwd=str(repo_dir),
        env=env,
        capture_output=True,
        text=True,
    )
    if proc.returncode not in (0, 1):
        raise RuntimeError(
            f"pytest baseline collection failed ({proc.returncode}): {proc.stderr or proc.stdout}"
        )
    node_ids: list[str] = []
    for line in proc.stdout.splitlines():
        stripped = line.strip()
        if " PASSED" in stripped and "::" in stripped:
            node_id = stripped.split(" PASSED", 1)[0].strip()
            node_ids.append(node_id)
    if not node_ids:
        raise RuntimeError("No passing baseline pytest node IDs were collected.")
    return node_ids


def _extract_exported_symbols(init_file: Path) -> list[str]:
    if not init_file.exists():
        return []
    tree = ast.parse(init_file.read_text(encoding="utf-8"))
    symbols: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                symbols.append(alias.asname or alias.name)
    return sorted(set(symbols))


def extract_codebase_context(
    repo_dir: Path,
    foundation: FoundationConfig,
    python_exe: str,
    max_regression_tests: int = 60,
) -> CodebaseContext:
    """Inspect source files, exports, commit history, and regression tests."""
    sha = _run_git(["rev-parse", "HEAD"], cwd=repo_dir)
    src_root = repo_dir / "src" / "click"
    source_files = sorted(
        p.relative_to(repo_dir).as_posix()
        for p in src_root.rglob("*.py")
    ) if src_root.exists() else []
    exported_symbols = _extract_exported_symbols(src_root / "__init__.py")
    log_raw = _run_git(["log", "-n", "40", "--pretty=format:%s"], cwd=repo_dir)
    recent_commits = [line for line in log_raw.splitlines() if line.strip()]

    all_node_ids = collect_pytest_node_ids(repo_dir, python_exe)
    # Sample evenly across test files so regression coverage is broad and fast.
    if len(all_node_ids) > max_regression_tests:
        step = max(1, len(all_node_ids) // max_regression_tests)
        regression_tests = all_node_ids[::step][:max_regression_tests]
    else:
        regression_tests = all_node_ids

    return CodebaseContext(
        repo=foundation.repo,
        base_commit=sha,
        source_files=source_files,
        exported_symbols=exported_symbols,
        recent_commits=recent_commits,
        regression_tests=regression_tests,
    )
