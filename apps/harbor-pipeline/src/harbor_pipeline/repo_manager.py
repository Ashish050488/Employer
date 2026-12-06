"""Git repository management, isolated worktrees, and codebase context extraction."""

from __future__ import annotations

import ast
import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from .config import (
    CACHE_DIR,
    DEFAULT_LOGS_DIR,
    PYTEST_VERSION,
    REGRESSION_EXCLUSIONS,
    FoundationConfig,
)
from .process_runner import parse_pytest_summary_line, run_streamed

# `git worktree add/remove/prune` mutate shared metadata in the main repository, so
# they are serialized when validations run in parallel.
_WORKTREE_LOCK = threading.Lock()
# Scratch worktrees live next to the shared click clone. The CLI and the factory
# service can run pipeline commands at the same time, so every process gets its
# own suffix and two runs never add or remove the same worktree path.
_PROCESS_WORKTREE_SUFFIX = f"{os.getpid()}-{uuid.uuid4().hex[:6]}"


def build_worktree_path(repo_dir: Path, name: str) -> Path:
    """Return a scratch worktree path that is unique to this process."""
    return repo_dir.parent / f"{name}-{_PROCESS_WORKTREE_SUFFIX}"


@dataclass(frozen=True)
class RegressionCollection:
    """Passing upstream tests at base_commit plus how they were collected."""

    node_ids: list[str]
    excluded: dict[str, str]
    python_version: str
    pytest_version: str
    platform_name: str
    skipped_count: int = 0


@dataclass(frozen=True)
class CodebaseContext:
    """Structured snapshot of the target repository at base_commit."""

    repo: str
    base_commit: str
    source_files: list[str]
    exported_symbols: frozenset[str]
    recent_commits: list[str]
    regression: RegressionCollection
    upstream_refs_checked: list[str] = field(default_factory=list)

    @property
    def regression_tests(self) -> list[str]:
        return self.regression.node_ids


def run_git(args: list[str], cwd: Path) -> str:
    """Run a git command and return its stripped stdout."""
    process = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return process.stdout.strip()


def ensure_base_repo(
    foundation: FoundationConfig,
    cache_dir: Path = CACHE_DIR,
    ref: str | None = None,
) -> tuple[Path, str]:
    """Ensure the foundation repository is cloned and checked out at base_commit.

    The clone is forced to LF line endings so generated patches and mutants are
    byte-identical to what the Linux Docker image sees, regardless of the host's
    global ``core.autocrlf`` setting.
    """
    cache_dir.mkdir(parents=True, exist_ok=True)
    repo_dir = cache_dir / foundation.slug
    target_ref = ref or foundation.base_commit

    if not (repo_dir / ".git").exists():
        subprocess.run(
            ["git", "-c", "core.autocrlf=false", "clone", foundation.repo_url, str(repo_dir)],
            check=True,
            capture_output=True,
            text=True,
        )

    if run_git(["config", "--local", "--default", "", "--get", "core.autocrlf"], repo_dir) != "false":
        run_git(["config", "core.autocrlf", "false"], repo_dir)
        run_git(["config", "core.eol", "lf"], repo_dir)
        run_git(["rm", "-rq", "--cached", "."], repo_dir)
        run_git(["reset", "-q", "--hard"], repo_dir)

    run_git(["checkout", "-q", "--detach", target_ref], cwd=repo_dir)
    sha = run_git(["rev-parse", "HEAD"], cwd=repo_dir)
    if len(sha) != 40:
        raise ValueError(f"Expected 40-char commit hash, got {sha!r}")
    return repo_dir, sha


def create_worktree(repo_dir: Path, base_commit: str, worktree_dir: Path) -> Path:
    """Create a clean detached git worktree at base_commit."""
    remove_worktree(repo_dir, worktree_dir)
    worktree_dir.parent.mkdir(parents=True, exist_ok=True)
    with _WORKTREE_LOCK:
        run_git(["worktree", "add", "--detach", str(worktree_dir), base_commit], cwd=repo_dir)
    return worktree_dir


def remove_worktree(repo_dir: Path, worktree_dir: Path) -> None:
    """Remove an existing git worktree cleanly if present."""
    with _WORKTREE_LOCK:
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


def git_diff_including_new_files(worktree: Path, exclude_paths: frozenset[str] = frozenset()) -> str:
    """Return ``git diff`` of the worktree, including untracked (new) files.

    New files are registered with ``git add --intent-to-add`` so they show up as
    ``new file mode`` hunks that ``git apply`` can recreate.
    """
    untracked_output = run_git(["ls-files", "--others", "--exclude-standard"], worktree)
    new_files = [path for path in untracked_output.splitlines() if path and path not in exclude_paths]
    if new_files:
        run_git(["add", "--intent-to-add", "--", *new_files], worktree)
    process = subprocess.run(
        ["git", "diff", "--no-color", "--no-ext-diff"],
        cwd=str(worktree),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return process.stdout


def pytest_environment(repo_dir: Path) -> dict[str, str]:
    """Environment that imports click from the given checkout's ``src``."""
    environment = os.environ.copy()
    source_dir = str(repo_dir / "src")
    existing = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = source_dir + (os.pathsep + existing if existing else "")
    environment.setdefault("PYTHONIOENCODING", "utf-8")
    return environment


def installed_pytest_version(python_executable: str) -> str:
    process = subprocess.run(
        [python_executable, "-c", "import pytest; print(pytest.__version__)"],
        capture_output=True,
        text=True,
        check=True,
    )
    return process.stdout.strip()


# Task containers run Linux (task.toml `os = "linux"`), whatever the host that collected the list.
TASK_PLATFORM = "linux"
# A Windows path inside a parameter id, e.g. `example\\__main__.py`: pytest escapes the literal
# backslash as two backslashes, followed by a file name with a short lower-case extension. ANSI ids such as
# `\x1b[0m` contain a single backslash and are identical on Linux, so they stay in the list.
_ESCAPED_WINDOWS_PATH_PATTERN = re.compile(r"\\\\[\w.-]+\.[a-z]{1,4}\b")
_WINDOWS_ONLY_TEST_MARKER = "windows"


def is_portable_to_task_platform(node_id: str, host_system: str) -> bool:
    """Return True if a node id collected on ``host_system`` is a real, running test on Linux.

    Parametrized ids that embed Windows paths are generated differently on Linux, so pytest
    reports them "not found" and exits 4, which fails the whole regression run. Tests named for
    Windows only skip on Linux, so they guard nothing there.
    """
    if host_system == TASK_PLATFORM:
        return True
    if _ESCAPED_WINDOWS_PATH_PATTERN.search(node_id):
        return False
    test_name = node_id.split("::")[-1].split("[", 1)[0].lower()
    return _WINDOWS_ONLY_TEST_MARKER not in test_name


def collect_passing_regression_tests(
    repo_dir: Path,
    python_executable: str,
    logs_dir: Path = DEFAULT_LOGS_DIR,
    exclusions: dict[str, str] | None = None,
) -> RegressionCollection:
    """Run the full upstream suite once and return every test that passes.

    No sampling: every passing node id is kept, except entries matching
    ``exclusions`` (documented environment-dependent tests).
    """
    active_exclusions = REGRESSION_EXCLUSIONS if exclusions is None else exclusions
    pytest_version = installed_pytest_version(python_executable)
    if pytest_version != PYTEST_VERSION:
        raise RuntimeError(
            f"Host pytest {pytest_version} does not match the Docker image pin {PYTEST_VERSION}. "
            f"Run: pip install pytest=={PYTEST_VERSION}"
        )

    passed_node_ids: list[str] = []
    seen_node_ids: set[str] = set()
    skipped_count = 0

    def handle_line(line: str) -> None:
        nonlocal skipped_count
        if line.startswith("SKIPPED"):
            # Grouped summary lines look like "SKIPPED [4] tests/x.py:60: reason".
            count_text = line.split("[", 1)[1].split("]", 1)[0] if line.startswith("SKIPPED [") else "1"
            skipped_count += int(count_text) if count_text.isdigit() else 1
            return
        parsed = parse_pytest_summary_line(line)
        if parsed is None:
            return
        outcome, node_id = parsed
        if outcome == "PASSED" and node_id not in seen_node_ids:
            seen_node_ids.add(node_id)
            passed_node_ids.append(node_id)

    result = run_streamed(
        [python_executable, "-m", "pytest", "-q", "-rA", "--tb=no", "-p", "no:cacheprovider"],
        cwd=repo_dir,
        environment=pytest_environment(repo_dir),
        log_path=logs_dir / "regression" / "base-suite.log",
        on_line=handle_line,
    )
    if result.return_code not in (0, 1):
        raise RuntimeError(
            f"pytest baseline collection failed ({result.return_code}):\n{result.tail}"
        )
    if not passed_node_ids:
        raise RuntimeError("No passing baseline pytest node IDs were collected.")

    host_system = platform.system().lower()
    kept: list[str] = []
    platform_excluded_count = 0
    for node_id in passed_node_ids:
        if any(pattern in node_id for pattern in active_exclusions):
            continue
        if not is_portable_to_task_platform(node_id, host_system):
            platform_excluded_count += 1
            continue
        kept.append(node_id)
    excluded = dict(active_exclusions)
    if platform_excluded_count:
        excluded[f"{platform_excluded_count} host-only tests"] = (
            f"collected on {host_system}; tasks run on {TASK_PLATFORM}. Node ids with Windows path "
            "separators do not exist there (pytest exits 4, zeroing every reward) and Windows-only "
            "tests only skip there"
        )
    return RegressionCollection(
        node_ids=kept,
        excluded=excluded,
        python_version=platform.python_version(),
        pytest_version=pytest_version,
        platform_name=f"{platform.system().lower()}-{platform.machine().lower()}",
        skipped_count=skipped_count,
    )


def extract_exported_symbols(init_file: Path) -> frozenset[str]:
    """Return the names re-exported from a package ``__init__``."""
    if not init_file.exists():
        return frozenset()
    tree = ast.parse(init_file.read_text(encoding="utf-8"))
    symbols: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                symbols.add(alias.asname or alias.name)
    return frozenset(symbols)


def newest_upstream_refs(repo_dir: Path, tag_count: int = 3) -> list[str]:
    """Return the newest release tags plus the default branch, for novelty checks."""
    tags = run_git(["tag", "--sort=-creatordate"], repo_dir).splitlines()[:tag_count]
    refs = [tag for tag in tags if tag]
    for branch in ("origin/main", "origin/stable"):
        try:
            run_git(["rev-parse", "--verify", "--quiet", branch], repo_dir)
            refs.append(branch)
        except subprocess.CalledProcessError:
            continue
    return refs


def upstream_contains_text(repo_dir: Path, refs: list[str], needle: str) -> list[str]:
    """Return the refs whose ``src/`` mentions ``needle`` (fixed string search)."""
    matches: list[str] = []
    for ref in refs:
        process = subprocess.run(
            ["git", "grep", "-q", "-F", needle, ref, "--", "src"],
            cwd=str(repo_dir),
            capture_output=True,
        )
        if process.returncode == 0:
            matches.append(ref)
    return matches


def extract_codebase_context(
    repo_dir: Path,
    foundation: FoundationConfig,
    python_executable: str = sys.executable,
    logs_dir: Path = DEFAULT_LOGS_DIR,
) -> CodebaseContext:
    """Inspect source files, exports, commit history, and regression tests."""
    sha = run_git(["rev-parse", "HEAD"], cwd=repo_dir)
    source_root = repo_dir / "src" / "click"
    source_files = (
        sorted(path.relative_to(repo_dir).as_posix() for path in source_root.rglob("*.py"))
        if source_root.exists()
        else []
    )
    exported_symbols = extract_exported_symbols(source_root / "__init__.py")
    log_output = run_git(["log", "-n", "40", "--pretty=format:%s"], cwd=repo_dir)
    recent_commits = [line for line in log_output.splitlines() if line.strip()]

    regression = collect_passing_regression_tests(repo_dir, python_executable, logs_dir)

    return CodebaseContext(
        repo=foundation.repo,
        base_commit=sha,
        source_files=source_files,
        exported_symbols=exported_symbols,
        recent_commits=recent_commits,
        regression=regression,
        upstream_refs_checked=newest_upstream_refs(repo_dir),
    )
