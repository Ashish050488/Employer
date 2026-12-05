"""Subprocess execution that streams output line-by-line to log files.

Long-running commands (pytest over the whole upstream suite, ``harbor run``) are never
buffered in memory: every line is written to a log file as it arrives and only a
bounded tail is kept for error messages.
"""

from __future__ import annotations

import subprocess
import time
from collections import deque
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

DEFAULT_TAIL_LINES = 60


@dataclass(frozen=True)
class StreamedResult:
    """Outcome of a streamed subprocess."""

    return_code: int
    log_path: Path
    tail: str
    duration_seconds: float


def run_streamed(
    command: Sequence[str],
    *,
    cwd: Path,
    log_path: Path,
    environment: Mapping[str, str] | None = None,
    tail_lines: int = DEFAULT_TAIL_LINES,
    on_line: Callable[[str], None] | None = None,
) -> StreamedResult:
    """Run ``command`` and stream merged stdout/stderr into ``log_path``.

    ``on_line`` is called for every output line, which lets callers parse results
    incrementally (for example collecting ``PASSED`` node ids) without holding the
    whole output in memory.
    """
    log_path.parent.mkdir(parents=True, exist_ok=True)
    recent_lines: deque[str] = deque(maxlen=tail_lines)
    started_at = time.monotonic()
    with log_path.open("w", encoding="utf-8", newline="\n") as log_file:
        log_file.write(f"$ {' '.join(command)}\n")
        process = subprocess.Popen(
            list(command),
            cwd=str(cwd),
            env=dict(environment) if environment is not None else None,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )
        assert process.stdout is not None
        for line in process.stdout:
            log_file.write(line)
            stripped = line.rstrip("\r\n")
            recent_lines.append(stripped)
            if on_line is not None:
                on_line(stripped)
        return_code = process.wait()
    return StreamedResult(
        return_code=return_code,
        log_path=log_path,
        tail="\n".join(recent_lines),
        duration_seconds=round(time.monotonic() - started_at, 3),
    )


def iter_log_lines(log_path: Path) -> Iterator[str]:
    """Yield lines of a log file lazily."""
    with log_path.open(encoding="utf-8", errors="replace") as log_file:
        for line in log_file:
            yield line.rstrip("\r\n")


def parse_pytest_summary_line(line: str) -> tuple[str, str] | None:
    """Parse a ``-rA`` short-summary line into ``(outcome, node_id)``.

    Example input: ``PASSED tests/test_basic.py::test_x[a-b]``. Failure lines carry a
    trailing `` - message`` that is stripped.
    """
    for outcome in ("PASSED", "FAILED", "ERROR", "SKIPPED", "XFAIL", "XPASS"):
        prefix = f"{outcome} "
        if line.startswith(prefix):
            node_id = line[len(prefix):]
            if outcome in ("FAILED", "ERROR") and " - " in node_id:
                node_id = node_id.split(" - ", 1)[0]
            node_id = node_id.strip()
            if "::" in node_id:
                return outcome, node_id
    return None
