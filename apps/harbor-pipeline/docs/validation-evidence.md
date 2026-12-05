# Validation Evidence

This page explains how to reproduce validation, where the evidence lives, and how to read it.
Results quoted here come only from files committed in `evidence/`. Anything that needs a fresh run
is marked **`[PLACEHOLDER: from run]`** and must be filled from real output, not invented.

---

## 1. Reproduce

Prerequisites: Docker running, Python ≥ 3.12, git, and `harbor==0.25.*` (installed by `scripts/setup.sh`).

```bash
cd apps/harbor-pipeline
bash scripts/setup.sh && source .venv/bin/activate

# Full matrix: Harbor lint + nop/oracle, 2 repeats per agent, Docker mode
python -m harbor_pipeline validate --repeat 2 --docker            # make validate REPEAT=2

# Mutation testing
python -m harbor_pipeline mutate                                  # make mutate

# Everything from scratch (init-base, generate, validate, mutate, status)
bash scripts/run-all.sh                                           # make run-all
```

Single task, exactly as in the spec:

```bash
harbor run -p tasks/click-duration-param-type -a nop    -k 1 -o jobs/nop    --no-delete -y
harbor run -p tasks/click-duration-param-type -a oracle -k 1 -o jobs/oracle --no-delete -y
find jobs/nop jobs/oracle -name reward.txt -exec sh -c 'echo "$1: $(cat "$1")"' _ {} \;
```

Without Docker, `validate --local-only` runs the same `tests/grade.py` against a fresh git worktree
at the base commit, applying `solution/solution.patch` for oracle. Evidence produced this way is
labelled `"execution_mode": "local-worktree"`. It is useful for quick checks but is **not** a Harbor
result.

`validate` exits 0 only if every task is lint-clean, every nop run is 0.0, every oracle run is 1.0,
and at least one task exists. That makes it usable as a CI gate.

---

## 2. Where the evidence lives

| File | Written by | Contents |
| --- | --- | --- |
| `evidence/evidence.json` | `validate` | Machine-readable report: run metadata, aggregate flags, per-task lint and per-trial rewards |
| `evidence/evidence.md` | `validate` | The same data as a Markdown table |
| `evidence/runs.jsonl` | pipeline commands (append-only) | One JSON line per run or trial event, so history survives re-runs |
| `evidence/mutation-report.json` / `.md` | `mutate` | Mutants per task, killed or survived, kill rate |
| `jobs/<task>-<agent>-run<N>/` | `validate` (Harbor `-o`) | Raw Harbor job output: `result.json`, per-trial `verifier/reward.txt`, `verifier/grade_report.json`, test stdout, agent logs. Git-ignored, so archive one representative run for the submission |
| `tasks/<slug>/tests/grade.py` | `generate` | The grader. Writes `reward.txt` and `grade_report.json` |

The web app page `/harbor` (`apps/frontend/src/app/(site)/harbor/page.tsx`) reads
`evidence/evidence.json` and the `tasks/` directory directly.

---

## 3. How to read `evidence.json`

```jsonc
{
  "generated_at": "2026-12-04T15:18:01.326665+00:00",
  "foundation_repo": "pallets/click",
  "base_commit": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
  "execution_mode": "harbor-docker",      // or "local-worktree"
  "repeat_trials": 2,                      // trials per agent per task
  "total_tasks": 3,
  "distinct_categories": ["parsing", "routing", "types"],
  "all_lint_passed": true,                 // harbor.lint, default rules minus shared-verifier
  "all_nop_zero": true,                    // every nop trial reward == 0.0 and harbor exit 0
  "all_oracle_one": true,                  // every oracle trial reward == 1.0 and harbor exit 0
  "tasks": [{
    "slug": "click-duration-param-type",
    "lint_passed": true, "lint_errors": [],
    "nop_runs":    [{"agent": "nop", "trial_index": 1, "reward": 0.0, "passed_expectation": true, "mode": "harbor-docker", ...}],
    "oracle_runs": [{"agent": "oracle", "trial_index": 1, "reward": 1.0, "passed_expectation": true, ...}],
    "repeatable_nop_zero": true,
    "repeatable_oracle_one": true
  }]
}
```

- In `harbor-docker` mode, `regression_passed`, `feature_passed` and `feature_total` are `null`.
  Harbor exposes only the scalar reward. The per-test breakdown is in the job folder at
  `jobs/<task>-<agent>-run<N>/**/verifier/grade_report.json`.
- In `local-worktree` mode those fields are filled from `grade.py`'s report.
- `reward: null` means Harbor found no reward file (environment or build crash). The run fails its
  expectation.

### Reading `grade_report.json` (per trial)

```jsonc
{
  "reward": 0.0,
  "regression_passed": true,               // all pass_to_pass nodes green
  "regression_count": 60,
  "feature_passed": 0, "feature_total": 5,
  "feature_results": {"tests/test_feature_duration.py::test_...": false, ...},
  "regression_tail": ""                    // last 1000 chars of pytest output if regressions failed
}
```

A correct **nop** run reads `regression_passed: true, feature_passed: 0` and reward 0.0. That shows
the reward is 0 because the feature is missing, not because the environment is broken. A correct
**oracle** run reads `regression_passed: true, feature_passed == feature_total` and reward 1.0.

---

## 4. Current committed results

From `evidence/evidence.md` (generated 2026-12-04T15:18Z, `harbor-docker`, 2 repeats):

| Task | Category | Lint | nop rewards | oracle rewards |
| --- | --- | --- | --- | --- |
| `click-duration-param-type` | types | PASS | 0.0, 0.0 | 1.0, 1.0 |
| `click-group-command-aliases` | routing | PASS | 0.0, 0.0 | 1.0, 1.0 |
| `click-mutually-exclusive-options` | parsing | PASS | 0.0, 0.0 | 1.0, 1.0 |

F2P counts per task: duration 5, mutually-exclusive 4, aliases 3 (from each `tests/fail_to_pass.json`).
Each task has 60 P2P nodes.

Final run for the submission (5 tasks): **`[PLACEHOLDER: from run]`**: paste the `evidence.md`
table, the `generated_at` timestamp, and the wall-clock time of `run-all`.

---

## 5. Mutation testing

**Why:** nop = 0.0 and oracle = 1.0 show the tests fail without the feature and pass with the
reference. They do not show the tests would catch a *wrong* implementation. Mutation testing
applies deliberately broken variants of each reference solution and checks that the feature tests
reject them (reward < 1.0, i.e. the mutant is **killed**).

**Run:** `python -m harbor_pipeline mutate` → `evidence/mutation-report.json`, `evidence/mutation-report.md`.

**How to read it:** for each task, the number of mutants generated, killed and survived, and the
kill rate (killed / total). A **surviving** mutant is a behaviour change the tests did not notice.
Either the instruction allows that behaviour (then the mutant is equivalent, so document it), or a
test is missing an assertion (then strengthen the blueprint or test and regenerate).

Results: **`[PLACEHOLDER: from run]`**: paste the per-task kill-rate table from
`evidence/mutation-report.md` and list every surviving mutant with a one-line explanation.

---

## 6. Failure cases and manual fixes

Record every failure seen during development and every manual intervention honestly. Judges weigh
automated reliability above manual corrections, so this list should be short. It must still be
complete.

### Known from the code and commit history

| # | Failure | Cause | Fix | Manual or automated |
| --- | --- | --- | --- | --- |
| 1 | Gemini requests rejected or responses not parsed | API key passed as query parameter; model returned fenced or lenient JSON | `x-goog-api-key` header, `strip_json_fences`, `json.loads(strict=False)` (commit `9712a73`) | Code fix (once); automated afterwards |
| 2 | Task scripts failing in Linux containers when generated on Windows | CRLF line endings | `packager._write_lf` writes every task file with `\n` | Code fix; automated |
| 3 | Interactive tests unreliable in headless containers | `pager`, `editor`, `launch` tests need a TTY or external program | Excluded from P2P collection (`-k "not pager and not editor and not launch"`) | Automated |
| 4 | LLM proposals rejected | Search block not found / tests pass on base / solution fails tests / novelty guard | Attempt discarded and retried (≤ 3 × count). `auto` mode tops up from blueprints | Automated |

### From the final run

| # | Task | Symptom | Root cause | Fix | Manual? |
| --- | --- | --- | --- | --- | --- |
| | **`[PLACEHOLDER: from run]`** | | | | |

LLM acceptance statistics for the final run (attempts, accepted, rejected by reason):
**`[PLACEHOLDER: from run]`** (count the `[warn] LLM task attempt N skipped:` lines or the
`runs.jsonl` events).

### Manual edits to generated packages

None should be needed. If any file under `tasks/` was hand-edited after generation, list it here
with the reason: **`[PLACEHOLDER: confirm "none" or list]`**.
