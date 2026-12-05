"""Stand-in for ``python -m harbor_pipeline`` used by tests and load tests (FACTORY_USE_FAKE_PIPELINE=true).

It accepts the same subcommands, prints log lines with ``[progress] N/M`` markers, sleeps between
lines, and ends with a JSON document like the real CLI. Behaviour is tuned with env vars:

  FACTORY_FAKE_PIPELINE_LINE_COUNT            lines to print per command (default 20)
  FACTORY_FAKE_PIPELINE_LINE_DELAY_SECONDS    sleep between lines (default 0.1)
  FACTORY_FAKE_PIPELINE_FAIL_COMMAND          subcommand that exits with code 1 (default: none)
  FACTORY_FAKE_PIPELINE_SPAWN_CHILD           "1" to start a sleeping child process (tree-kill tests)
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time

PROGRESS_INTERVAL_LINES = 5


def main(arguments: list[str]) -> int:
    command = arguments[0] if arguments else "status"
    line_count = int(os.environ.get("FACTORY_FAKE_PIPELINE_LINE_COUNT", "20"))
    line_delay_seconds = float(os.environ.get("FACTORY_FAKE_PIPELINE_LINE_DELAY_SECONDS", "0.1"))
    failing_command = os.environ.get("FACTORY_FAKE_PIPELINE_FAIL_COMMAND", "")
    child_process = None
    if os.environ.get("FACTORY_FAKE_PIPELINE_SPAWN_CHILD") == "1":
        child_process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(600)"])
        print(f"[fake] spawned child process {child_process.pid}", flush=True)

    print(f"[fake] starting {command} {' '.join(arguments[1:])}".rstrip(), flush=True)
    for line_number in range(1, line_count + 1):
        print(f"[fake] {command} working on item {line_number}", flush=True)
        if line_number % PROGRESS_INTERVAL_LINES == 0 or line_number == line_count:
            print(f"[progress] {line_number}/{line_count} {command} item {line_number}", flush=True)
        if line_number == max(1, line_count // 2):
            print(f"[warn] {command}: simulated warning on stderr", file=sys.stderr, flush=True)
        time.sleep(line_delay_seconds)

    if command == failing_command:
        print(f"[fake] {command} failed deliberately", file=sys.stderr, flush=True)
        return 1
    print(json.dumps(_build_final_document(command, arguments), indent=2), flush=True)
    if child_process is not None:
        child_process.wait()
    return 0


def _build_final_document(command: str, arguments: list[str]) -> object:
    if command == "generate":
        count = int(arguments[arguments.index("--count") + 1]) if "--count" in arguments else 3
        return [
            {"slug": f"fake-task-{index}", "title": f"Fake task {index}", "category": "fake", "mode": "blueprint",
             "lint_errors": []}
            for index in range(1, count + 1)
        ]
    if command == "validate":
        return {"total_tasks": 3, "all_lint_passed": True, "all_nop_zero": True, "all_oracle_one": True,
                "execution_mode": "fake"}
    return {"command": command, "ok": True}


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
