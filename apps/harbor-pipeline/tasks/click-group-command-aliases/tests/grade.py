"""Track 1 fail-to-pass / pass-to-pass pytest grader for Harbor.

This module is copied verbatim into every task as ``tests/grade.py`` and runs inside
the task container, so it must only use the standard library.

Reward rules (from the hackathon specification):
- any pass-to-pass (regression) test fails  -> 0.0
- every fail-to-pass (feature) test passes  -> 1.0
- otherwise                                 -> share of passing feature tests
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from collections import deque
from pathlib import Path

FEATURE_TEST_GLOB = "test_feature_*.py"
TAIL_LINE_COUNT = 40
MAX_REPORTED_FAILURES = 50


def compute_reward(regression_passed: bool, feature_passed: int, feature_total: int) -> float:
    """Apply the specification's reward formula."""
    if not regression_passed or feature_total <= 0:
        return 0.0
    if feature_passed >= feature_total:
        return 1.0
    return round(feature_passed / feature_total, 6)


def parse_summary_line(line: str) -> tuple[str, str] | None:
    """Parse a pytest ``-rA`` short-summary line into ``(outcome, node_id)``."""
    for outcome in ("PASSED", "FAILED", "ERROR"):
        prefix = outcome + " "
        if line.startswith(prefix):
            node_id = line[len(prefix):]
            if outcome != "PASSED" and " - " in node_id:
                node_id = node_id.split(" - ", 1)[0]
            node_id = node_id.strip()
            if "::" in node_id:
                return outcome, node_id
    return None


def run_pytest(repo_dir: Path, node_ids: list[str], log_path: Path) -> tuple[int, set[str], set[str], str]:
    """Run pytest once for ``node_ids``, streaming output to ``log_path``.

    Returns ``(return_code, passed_ids, failed_ids, tail)``.
    """
    environment = os.environ.copy()
    source_dir = str(repo_dir / "src")
    existing = environment.get("PYTHONPATH")
    environment["PYTHONPATH"] = source_dir + (os.pathsep + existing if existing else "")
    environment.setdefault("PYTHONIOENCODING", "utf-8")

    # Node ids go through a file to stay under command-line length limits.
    args_file = log_path.with_suffix(".args")
    args_file.write_text("\n".join(node_ids) + "\n", encoding="utf-8")
    command = [
        sys.executable, "-m", "pytest", "-q", "-rA", "--tb=short",
        "-p", "no:cacheprovider", "@" + str(args_file),
    ]
    passed_ids: set[str] = set()
    failed_ids: set[str] = set()
    tail: deque[str] = deque(maxlen=TAIL_LINE_COUNT)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("w", encoding="utf-8", newline="\n") as log_file:
        process = subprocess.Popen(
            command,
            cwd=str(repo_dir),
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        assert process.stdout is not None
        for raw_line in process.stdout:
            log_file.write(raw_line)
            line = raw_line.rstrip("\r\n")
            tail.append(line)
            parsed = parse_summary_line(line)
            if parsed is None:
                continue
            outcome, node_id = parsed
            if outcome == "PASSED":
                passed_ids.add(node_id)
            else:
                failed_ids.add(node_id)
        return_code = process.wait()
    return return_code, passed_ids, failed_ids, "\n".join(tail)


def grade(repo_dir: Path, tests_dir: Path, reward_file: Path) -> dict[str, object]:
    fail_to_pass: list[str] = json.loads((tests_dir / "fail_to_pass.json").read_text(encoding="utf-8"))
    pass_to_pass: list[str] = json.loads((tests_dir / "pass_to_pass.json").read_text(encoding="utf-8"))
    output_dir = reward_file.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    copied_files: list[Path] = []
    target_tests_dir = repo_dir / "tests"
    target_tests_dir.mkdir(parents=True, exist_ok=True)
    for test_file in sorted(tests_dir.glob(FEATURE_TEST_GLOB)):
        destination = target_tests_dir / test_file.name
        shutil.copy2(test_file, destination)
        copied_files.append(destination)

    try:
        regression_passed = True
        regression_failures: list[str] = []
        regression_tail = ""
        if pass_to_pass:
            return_code, passed_ids, failed_ids, regression_tail = run_pytest(
                repo_dir, pass_to_pass, output_dir / "regression.log"
            )
            missing = [node_id for node_id in pass_to_pass if node_id not in passed_ids]
            regression_passed = return_code == 0 and not missing
            regression_failures = sorted(failed_ids | set(missing))[:MAX_REPORTED_FAILURES]

        feature_results: dict[str, bool] = {}
        feature_tail = ""
        if fail_to_pass:
            _, passed_ids, _, feature_tail = run_pytest(repo_dir, fail_to_pass, output_dir / "feature.log")
            feature_results = {node_id: node_id in passed_ids for node_id in fail_to_pass}

        feature_passed = sum(1 for passed in feature_results.values() if passed)
        feature_total = len(fail_to_pass)
        reward = compute_reward(regression_passed, feature_passed, feature_total)
        reward_file.write_text(f"{reward}\n", encoding="utf-8")

        report: dict[str, object] = {
            "reward": reward,
            "regression_passed": regression_passed,
            "regression_count": len(pass_to_pass),
            "regression_failures": regression_failures,
            "feature_passed": feature_passed,
            "feature_total": feature_total,
            "feature_results": feature_results,
            "regression_tail": "" if regression_passed else regression_tail,
            "feature_tail": "" if feature_passed == feature_total else feature_tail,
        }
        (output_dir / "grade_report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report
    finally:
        for destination in copied_files:
            if destination.exists():
                destination.unlink()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--tests-dir", type=Path, required=True)
    parser.add_argument("--reward-file", type=Path, required=True)
    args = parser.parse_args()
    report = grade(args.repo, args.tests_dir, args.reward_file)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
