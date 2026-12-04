"""Track 1 fail-to-pass & pass-to-pass pytest grader for Harbor."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def _run_pytest(repo_dir: Path, node_ids: list[str]) -> tuple[int, str]:
    env = os.environ.copy()
    src_dir = repo_dir / "src"
    env["PYTHONPATH"] = str(src_dir) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short", *node_ids],
        cwd=str(repo_dir),
        env=env,
        capture_output=True,
        text=True,
    )
    return proc.returncode, (proc.stdout + "\n" + proc.stderr).strip()


def grade(repo_dir: Path, tests_dir: Path, reward_file: Path) -> dict[str, object]:
    fail_to_pass: list[str] = json.loads(
        (tests_dir / "fail_to_pass.json").read_text(encoding="utf-8")
    )
    pass_to_pass: list[str] = json.loads(
        (tests_dir / "pass_to_pass.json").read_text(encoding="utf-8")
    )

    copied_files: list[Path] = []
    target_tests_dir = repo_dir / "tests"
    target_tests_dir.mkdir(parents=True, exist_ok=True)
    for test_file in sorted(tests_dir.glob("test_feature_*.py")):
        dest = target_tests_dir / test_file.name
        shutil.copy2(test_file, dest)
        copied_files.append(dest)

    try:
        regression_passed = True
        regression_output = ""
        if pass_to_pass:
            rc, regression_output = _run_pytest(repo_dir, pass_to_pass)
            regression_passed = rc == 0

        passed_features = 0
        feature_results: dict[str, bool] = {}
        for node_id in fail_to_pass:
            rc, _ = _run_pytest(repo_dir, [node_id])
            ok = rc == 0
            feature_results[node_id] = ok
            if ok:
                passed_features += 1

        total_features = len(fail_to_pass)
        if not regression_passed or total_features == 0:
            reward = 0.0
        elif passed_features == total_features:
            reward = 1.0
        else:
            reward = round(passed_features / total_features, 6)

        reward_file.parent.mkdir(parents=True, exist_ok=True)
        reward_file.write_text(f"{reward}\n", encoding="utf-8")

        report = {
            "reward": reward,
            "regression_passed": regression_passed,
            "regression_count": len(pass_to_pass),
            "feature_passed": passed_features,
            "feature_total": total_features,
            "feature_results": feature_results,
            "regression_tail": regression_output[-1000:] if not regression_passed else "",
        }
        report_file = reward_file.parent / "grade_report.json"
        report_file.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        return report
    finally:
        for dest in copied_files:
            if dest.exists():
                dest.unlink()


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
