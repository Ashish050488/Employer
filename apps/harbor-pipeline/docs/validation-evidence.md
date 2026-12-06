# Validation Evidence

This page explains how to reproduce validation, where the evidence lives, and how to read it.
Results quoted here come only from files committed in `evidence/`, produced by real command runs.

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

That first run used 3 tasks and a 60-test regression sample. It is superseded by the run below.

**Current run** (local-worktree mode, 2 trials per agent, 4 parallel jobs; the run ID and
timings are in `evidence/evidence.md`). Every task uses the **full 2,329-test** regression list:

| Task | Category | Generator | Lint | nop rewards | oracle rewards | Feature tests (oracle) |
| --- | --- | --- | --- | --- | --- | --- |
| `click-duration-param-type` | types | blueprint | PASS | 0.0, 0.0 | 1.0, 1.0 | 7/7 |
| `click-envvar-file-values` | environment | blueprint | PASS | 0.0, 0.0 | 1.0, 1.0 | 6/6 |
| `click-group-command-aliases` | routing | blueprint | PASS | 0.0, 0.0 | 1.0, 1.0 | 4/4 |
| `click-help-option-sections` | formatting | blueprint | PASS | 0.0, 0.0 | 1.0, 1.0 | 5/5 |
| `click-invoke-parameter-source` | context | blueprint | PASS | 0.0, 0.0 | 1.0, 1.0 | 6/6 |
| `click-mutually-exclusive-options` | parsing | blueprint | PASS | 0.0, 0.0 | 1.0, 1.0 | 7/7 |
| `click-prompt-max-attempts` | termui | blueprint | PASS | 0.0, 0.0 | 1.0, 1.0 | 5/5 |
| `click-runner-terminal-size` | testing | blueprint | PASS | 0.0, 0.0 | 1.0, 1.0 | 5/5 |

Source: `evidence/evidence.md`, rebuilt from `evidence/runs.jsonl`. **Docker-mode validation of
all eight tasks still has to be rerun**: the Docker daemon was not available for this run (see
section 3 for the commands).

---

<a id="linux-check"></a>
## 4b. Linux check (stand-in for Docker)

Harbor grades tasks in Linux containers. Docker was not available on the development machine, so
every task was also graded on **Linux** (WSL Ubuntu, Python 3.12, pytest 8.4.1, the same pinned
version as the task images). For each task and agent the check:

1. extracted click at the task's `base_commit`;
2. applied `solution/solution.patch` for `oracle`, and changed nothing for `nop`;
3. ran the task's own `tests/grade.py` exactly as `tests/test.sh` does.

| Task | nop: regression / features / reward | oracle: regression / features / reward |
| --- | --- | --- |
| `click-duration-param-type` | 2329 pass / 0 of 7 / **0.0** | 2329 pass / 7 of 7 / **1.0** |
| `click-envvar-file-values` | 2329 pass / 0 of 6 / **0.0** | 2329 pass / 6 of 6 / **1.0** |
| `click-group-command-aliases` | 2329 pass / 0 of 4 / **0.0** | 2329 pass / 4 of 4 / **1.0** |
| `click-help-option-sections` | 2329 pass / 0 of 5 / **0.0** | 2329 pass / 5 of 5 / **1.0** |
| `click-invoke-parameter-source` | 2329 pass / 0 of 6 / **0.0** | 2329 pass / 6 of 6 / **1.0** |
| `click-mutually-exclusive-options` | 2329 pass / 0 of 7 / **0.0** | 2329 pass / 7 of 7 / **1.0** |
| `click-prompt-max-attempts` | 2329 pass / 0 of 5 / **0.0** | 2329 pass / 5 of 5 / **1.0** |
| `click-runner-terminal-size` | 2329 pass / 0 of 5 / **0.0** | 2329 pass / 5 of 5 / **1.0** |

This check found failure case 6: the earlier list, collected on Windows, made pytest exit 4 on
Linux. This is still not a Docker run. The official `harbor run` nop/oracle passes have to be rerun
with Docker (section 1).

## 4c. Fresh-clone repeatability check

On 2026-12-06 the pushed branch was cloned into an empty folder and run from nothing (including
a new download of click): the unit tests passed, and
`run-all --mode blueprint --local-only --repeat 1 --skip-mutate` exited 0 with all 8 tasks at
nop 0.0 and oracle 1.0. `git status` afterwards showed **no change under `tasks/`**: the
regenerated packages were byte-identical to the committed ones. Only the evidence logs changed.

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

**Results** (latest `mutate` run, see `evidence/mutation-report.md`): overall kill rate **0.952 (199/209)** (run `mutate-20261205T194928Z-fceb1f`).

| Task | Mutants | Killed | Survived | Kill rate |
| --- | --- | --- | --- | --- |
| `click-duration-param-type` | 40 | 38 | 2 | 0.95 |
| `click-envvar-file-values` | 21 | 20 | 1 | 0.952 |
| `click-group-command-aliases` | 30 | 30 | 0 | 1.0 |
| `click-help-option-sections` | 12 | 12 | 0 | 1.0 |
| `click-invoke-parameter-source` | 17 | 16 | 1 | 0.941 |
| `click-mutually-exclusive-options` | 32 | 29 | 3 | 0.906 |
| `click-prompt-max-attempts` | 32 | 30 | 2 | 0.9375 |
| `click-runner-terminal-size` | 25 | 24 | 1 | 0.96 |

By operator: `delete-raise` 12/13, `flip-comparison` 43/43, `negate-condition` 52/52,
`replace-return` 22/23, `flip-boolean` 24/28, `revert-hunk` 46/50. Every surviving mutant is listed with its diff in
`evidence/mutation-report.md`. Most are equivalent mutants: a `__repr__` return value,
type-only overloads or annotations, `or`/`and` flips in fallback code that tests cannot
observe, a deleted `raise TypeError` whose fallthrough (calling `None`) raises `TypeError` anyway,
and a duplicate up-front validation call in `CliRunner.invoke` that `isolation()` repeats.

Mutation testing also improved a task. The mutually-exclusive tests never referred to options
by their kebab-case name, short flag or secondary flag, so mutants there survived. A test was
added to the blueprint and the task regenerated, raising its kill rate from 0.656 to 0.875. The
fairness audit ([task-quality-audit.md](task-quality-audit.md)) added tests for unknown and
self-references, which raised it to 0.906.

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
| 3 | Regression list too weak to catch damage | P2P was a 60-test sample that also excluded `pager`, `editor` and `launch` tests | P2P is now every test that passes at the base commit and exists on Linux (2,329) | Automated |
| 4 | LLM proposals rejected | Search block not found / tests pass on base / solution fails tests / novelty guard | Attempt discarded and retried (≤ 3 × count). `auto` mode tops up from blueprints | Automated |

### From the final run

| # | Task | Symptom | Root cause | Fix | Manual? |
| --- | --- | --- | --- | --- | --- |
| 1 | `click-envvar-file-values`, `click-help-option-sections` | oracle reward 0.0 on both trials (run `validate-20261205T181953Z-689336`) | Both reference solutions added keys to `Option.to_info_dict()`, which broke 6 upstream tests. The old 60-test sample would have missed this | Solutions fixed in `blueprints.py` and regenerated. The generator now runs the full regression suite on every candidate and rejects regressions automatically | Blueprint source fixed once; check automated |
| 2 | `click-envvar-file-values` | Novelty guard rejected the feature as already upstream | The `_FILE` marker matched `STDIN_FILENO` in click's source (false positive) | Marker tightened; the rejection stays in `evidence/generation.jsonl` | Marker edited once |
| 3 | `click-mutually-exclusive-options` | Mutation kill rate 0.656 | Tests did not cover kebab-case names, short flags or secondary flags | Test added to the blueprint (kill rate now 0.875) | Blueprint source edited once |
| 4 | All tasks | `solve.sh` / `test.sh` checked out with CRLF line endings on Windows | Git `autocrlf` rewrote files on checkout | `.gitattributes` forces LF for the whole pipeline folder; files restored | Repository config, once |
| 5 | `click-invoke-parameter-source`, `click-mutually-exclusive-options` | Two oracle trials crashed with `git worktree add ... exit status 128` (reward null) in run `validate-20261205T194051Z-8ad8c0` | The factory service on port 8000 started its own `validate` run at the same moment and used the same `.cache/verify-<slug>-<agent>-<n>` worktree paths | Rerun with no concurrent run (`validate-20261205T194739Z-458a84`): 32/32 trials as expected. Both runs stay in `runs.jsonl`. Next step: add the run ID to worktree names or take a cross-process lock | Rerun, no code change |
| 6 | All tasks | None locally: every check passed on the Windows host | `pass_to_pass` was collected on Windows. 3 ids embed Windows paths and do not exist on Linux, so in Harbor's Linux containers pytest would exit 4 and **every nop and oracle reward would be 0.0**. Found by running the regression list on Linux (WSL) | Collection drops Windows-path ids and Windows-only tests when run off Linux (`is_portable_to_task_platform`, unit-tested); all tasks regenerated; verified on Linux (section 4b) | Code fix; automated |

**LLM generation statistics:** no LLM run has been made for the submitted tasks: no model API
key was set in the pipeline's environment. All eight tasks are `generator_mode = "blueprint"`.
The LLM path (schema validation, repair loop, forced test filename) is covered by unit tests
with a mocked model. `evidence/generation.jsonl` records every generation attempt and novelty
check.

### Manual edits to generated packages

None. No file under `tasks/` was edited by hand after generation. Every fix above was made in the
generator or blueprint source, and the affected task was regenerated.
