# Submission Checklist: Innodata AI Hackathon, Track 1

Deadline: **6 Dec 2026, 11:59 PM IST**. Status key: ✅ done · 🟡 needs a run or action before
submission · ❌ open gap.

Paths are relative to `apps/harbor-pipeline/`.

---

## A. Judging criteria

### 1. Working Implementation (25%)

| Evidence | Where / command | Status |
| --- | --- | --- |
| Automated pipeline, not hand-made tasks | `src/harbor_pipeline/` · `python -m harbor_pipeline run-all` | ✅ code + `run-all` in `cli.py` · ⚠️ all 8 committed tasks come from blueprints; no LLM-generated task yet (no API key was set) |
| Clean setup on Linux/macOS | `bash scripts/setup.sh` / `make setup` | ✅ |
| One-command end-to-end run | `bash scripts/run-all.sh` / `make run-all` | ✅ |
| Standardized Docker execution | `Dockerfile`, `.dockerignore`, `scripts/docker-run.sh`, `make docker-run` | ✅ written · 🟡 build and run once on a Linux host with Docker (not built yet: no daemon on the authoring machine) |
| Pipeline unit tests | `make test` (`tests/test_pipeline.py`) | ✅ |
| Runs without model keys | `generate --mode blueprint` / `auto` fallback | ✅ |
| Setup and run instructions | `README.md` | ✅ |

### 2. Accuracy & Validation (25%)

| Evidence | Where / command | Status |
| --- | --- | --- |
| nop = 0.0 for every task (`harbor run -a nop -k 1 ... --no-delete -y`) | `make validate` → `evidence/evidence.json` (`all_nop_zero`) | ✅ 8/8 tasks, 2 repeats (local-worktree) · 🟡 Docker rerun pending |
| oracle = 1.0 for every task | same (`all_oracle_one`) | ✅ 8/8 tasks (local-worktree) · 🟡 Docker rerun pending |
| Reward formula follows the spec (regression gate, share of F2P, null on crash) | `tests/grade.py` in each task · [technical-explanation.md §3](technical-explanation.md#3-accuracy--validation-25) | ✅ |
| SWE-bench `fail_to_pass.json` / `pass_to_pass.json` | `tasks/*/tests/` | ✅ |
| F2P fails on base and passes on solution, checked at generation | `task_generator.py` | ✅ |
| Repeatability (N trials) | `validate --repeat N` | ✅ |
| Harbor lint | in-process `lint_task` ✅ · `harbor lint tasks/*/` CLI reports `shared-verifier` | 🟡 add `[metadata.harbor.lint] ignore = ["shared-verifier"]` to task.toml, or explain (see [harbor-reference.md](harbor-reference.md#deviations)) |
| Mutation testing | `make mutate` → `evidence/mutation-report.{json,md}` | ✅ 199/209 mutants killed (0.952) |
| Test logs, execution metrics | `evidence/runs.jsonl`, `jobs/` (git-ignored, archive one run) | ✅ `runs.jsonl` committed (256 trials, including failed runs) |
| Failure cases and manual fixes | [validation-evidence.md](validation-evidence.md#failure-cases-and-manual-fixes) | 🟡 fill the placeholders from real runs |

### 3. Meaningful Variation (20%)

| Evidence | Where | Status |
| --- | --- | --- |
| **5 distinct tasks** from one repo (spec requirement) | `tasks/` | ✅ 8 tasks in 8 categories: types, parsing, routing, formatting, termui, environment, testing, context |
| Differ in behaviour, rules and interactions | [technical-explanation.md §4.1](technical-explanation.md#41-category-spread) | ✅ table covers all 8 |
| Automated novelty guard (exports, commits, Jaccard 0.55 / 0.70) | `novelty.py` | ✅ |
| Category spread | `task.toml` `[metadata].category` | ✅ 3 categories |

### 4. Originality & Engineering (15%)

| Evidence | Where | Status |
| --- | --- | --- |
| Features absent upstream (main + latest release) | [upstream-novelty-check.md](upstream-novelty-check.md) | ✅ (3 features checked against main @ 08b803cf, CHANGES.md 8.6.0 unreleased) |
| Reuse of Harbor `TaskConfig`/lint, git worktrees, pytest | [technical-explanation.md §5](technical-explanation.md#5-originality--engineering-15) | ✅ |
| Generator–verifier split, key rotation, deterministic fallback | same | ✅ |
| Harbor conformance review | [harbor-reference.md](harbor-reference.md) | ✅ |

### 5. Practical Impact & Clarity (15%)

| Evidence | Where | Status |
| --- | --- | --- |
| Why task factories matter | [technical-explanation.md §6](technical-explanation.md#6-practical-impact--clarity-15) | ✅ |
| Clear instructions (API, semantics, errors; no test leakage) | `tasks/*/instruction.md` | ✅ |
| Walkthrough demo video | [demo-video-script.md](demo-video-script.md) | 🟡 record and upload, then link it here |
| Web view of results | `apps/frontend` route `/harbor` | ✅ |

---

## B. Spec deliverables

| Spec item | Satisfied by | Status |
| --- | --- | --- |
| Runnable source code in a **clean repository** with setup and run instructions | `README.md`; extract with [standalone-repository.md](standalone-repository.md) | 🟡 do the `git subtree split` and push the standalone repo |
| Sample outputs: task packages tagged to the starting commit | `tasks/*/task.toml` → `[metadata] base_commit = "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1"`, `release_tag = "8.5.1"` | ✅ 8 task packages |
| Validation evidence: logs, metrics, failure cases, manual fixes, mutation testing | `evidence/`, [validation-evidence.md](validation-evidence.md) | ✅ failure cases and fixes documented · 🟡 Docker rerun pending |
| Technical explanation: design decisions, assumptions, reused components, model choices, variation strategy | [technical-explanation.md](technical-explanation.md) | ✅ |
| Declaration of all tools and models | [technical-explanation.md §9](technical-explanation.md#9-tools-and-models-used-mandatory-declaration) | ✅ · 🟡 add any other assistant used by the team |
| Walkthrough demo video (end to end) | [demo-video-script.md](demo-video-script.md) | 🟡 |

## C. Task package rules (spec, per task)

| Rule | How it is met | Status |
| --- | --- | --- |
| Feature development or behaviour change, not a bug fix | All samples add new public API or behaviour | ✅ |
| Starts from a real commit where existing tests pass; no modified repository | `environment/Dockerfile` clones and checks out `base_commit` with no edits | ✅ |
| Full 40-char hash in `task.toml` | `[metadata].base_commit` (length checked in `packager.py`) | ✅ |
| Licence recorded | `[metadata].license = "BSD-3-Clause"` | ✅ |
| `instruction.md` is the only agent-visible file | Tests and solution are uploaded only for the verifier and oracle | ✅ |
| `solution/` holds a code patch | `solution.patch` + `solve.sh` (`git apply`) | ✅ |
| `tests/` has feature tests, regression list, runners, F2P/P2P JSON | `test_feature_*.py`, `pass_to_pass.json`, `test.sh`, `grade.py`, `fail_to_pass.json` | ✅ |
| `environment/` Dockerfile builds the repo at the commit | yes | ✅ |
| Uses the repo's own language, dependencies and runner (Python, `pip install -e .`, pytest) | yes | ✅ |
| Features do not exist upstream | [upstream-novelty-check.md](upstream-novelty-check.md) | ✅ |
| No tests needing external network or real credentials | Tests are pure pytest + `CliRunner` | ✅ (consider `[verifier] network_mode = "no-network"`) |
| No security-exploit content | n/a | ✅ |

## D. Before you press submit

1. `make run-all COUNT=5 REPEAT=2` on a Linux host with Docker. Commit `tasks/` and `evidence/`.
2. `make lint`. Resolve or document the `shared-verifier` findings.
3. Fill in the placeholders in `validation-evidence.md` from the real run.
4. Record the video following `demo-video-script.md` and add the link here.
5. Extract the standalone repository ([standalone-repository.md](standalone-repository.md)), clone
   it fresh, and run `bash scripts/docker-run.sh run-all` once from the clone.
6. Confirm §9 of the technical explanation lists every tool and model used.

## Sync notes (docs vs. code)

The docs describe the CLI as `init-base`, `generate --count N --mode auto|llm|blueprint`,
`validate --repeat N [--local-only|--docker] [--jobs N]`, `mutate`, `run-all`, `status`, with
evidence streamed to `evidence/runs.jsonl`. Checked against `src/harbor_pipeline/cli.py` on 2026-12-06: all present.
`scripts/run-all.sh` detects missing `run-all`, `mutate` or `--jobs` and falls back automatically.
`make validate` passes `--jobs` and will fail if that flag does not exist.
