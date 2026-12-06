# Technical Explanation: Track 1 Coding Task Factory

**Repository:** `pallets/click` · **Starting point:** release tag `8.5.1`, commit
`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` · **Task format:** Harbor `0.25.x` (pinned `harbor==0.25.0`)
· **Pipeline language:** Python 3.12

This document covers design decisions, core assumptions, reused components, model choices, the task
variation strategy, validation, and known limitations. Sections 2–6 follow the five judging criteria
in order. Section 9 declares every tool and model used, as the spec requires.

---

## 1. Summary

The factory is a CLI (`python -m harbor_pipeline`) that:

1. **Pins** click at a release tag and checks the full 40-character SHA (`init-base`).
2. **Reads the codebase**: source files, public exports from `click/__init__.py`, the last 40 commit
   subjects, and the pytest node IDs that pass at the base commit (`repo_manager.extract_codebase_context`).
3. **Proposes features** with an LLM, or takes them from deterministic blueprints. A **novelty
   guard** rejects any feature that already exists upstream or overlaps an earlier task.
4. **Builds and checks each task in a throwaway git worktree.** The feature tests must **fail** on
   the untouched base and **pass** after the reference change. The reference change is then captured
   as a `git diff`.
5. **Packages** a Harbor task. `task.toml` is validated with Harbor's own `TaskConfig` and the package
   is checked with Harbor's own linter.
6. **Validates** every package through the spec's matrix: `harbor run -a nop` must give 0.0 and
   `harbor run -a oracle` must give 1.0, repeated N times.
7. **Mutation-tests** the reference solutions. Deliberately broken implementations must lower the
   reward, which shows the tests check behaviour.
8. **Records evidence** (`evidence/evidence.json`, `evidence.md`, `runs.jsonl`, `mutation-report.*`).
   The `/harbor` page in the web app renders it.

```mermaid
flowchart LR
    subgraph Input
        A[pallets/click<br/>tag 8.5.1<br/>cf19179e...]
    end
    subgraph Context["Codebase context (repo_manager)"]
        B[git clone + checkout --detach<br/>verify 40-char SHA]
        C[source files, public exports,<br/>recent commits, passing pytest node IDs]
    end
    subgraph Propose["Feature proposal (task_generator)"]
        D{LLM key set?}
        E[LLM proposal<br/>Gemini / OpenAI-compatible]
        F[Verified blueprints]
        G[Novelty guard<br/>exports · commits · Jaccard vs prior tasks]
    end
    subgraph Build["Build + verify in git worktree"]
        H[write feature tests]
        I[pytest on base -> must FAIL]
        J[apply edits / blueprint solution]
        K[pytest -> must PASS]
        L[git diff -> solution.patch]
    end
    subgraph Package["Package (packager)"]
        M[instruction.md · task.toml · environment/Dockerfile<br/>solution/ · tests/ fail_to_pass + pass_to_pass + grade.py]
        N[Harbor TaskConfig + harbor.lint]
    end
    subgraph Validate["Validate (validator, Docker)"]
        O[harbor run -a nop -> 0.0]
        P[harbor run -a oracle -> 1.0]
        Q[mutation testing -> reward < 1.0]
    end
    R[(evidence/*.json, *.md, runs.jsonl)]
    S[/harbor web page/]

    A --> B --> C --> D
    D -- yes --> E --> G
    D -- no / top-up --> F --> G
    G -- rejected --> D
    G -- accepted --> H --> I --> J --> K --> L --> M --> N --> O & P & Q --> R --> S
```

### Module map

| Module | Responsibility |
| --- | --- |
| `config.py` | `FoundationConfig` for click: repo URL, tag, **base commit**, license, install and test commands, base image `python:3.12-slim` |
| `repo_manager.py` | Clone and pin, create and remove isolated `git worktree`s, collect passing pytest node IDs, extract exports and recent commits |
| `blueprints.py` | Hand-verified feature recipes (instruction, tests, exact source edits) used offline or as fallback |
| `llm_client.py` | Provider-agnostic JSON client (Gemini or OpenAI-compatible) that rotates keys on 429/5xx |
| `novelty.py` | Novelty and dedup guard (upstream symbols, upstream commits, Jaccard similarity against existing tasks) |
| `task_generator.py` | Orchestrates propose, verify in worktree, diff, package. Retries LLM attempts up to `3 × count` |
| `packager.py` | Writes the Harbor task directory (LF line endings), validates `task.toml` with Harbor `TaskConfig`, runs `harbor.lint` |
| `validator.py` | Harbor lint plus the repeated nop/oracle matrix (Docker `harbor run`, or local worktree grading), writes evidence |
| `cli.py` | `init-base`, `generate`, `validate`, `mutate`, `run-all`, `status` |

---

## 2. Working Implementation (25%)

**What runs:** one command produces and checks tasks from a clean machine:

```bash
bash scripts/setup.sh && bash scripts/run-all.sh          # host venv
bash scripts/docker-run.sh run-all                        # standardized pipeline container
```

### Design decisions for repeatability

| Decision | Why |
| --- | --- |
| Pin by **tag plus full SHA**, then check `len(sha) == 40` after `checkout --detach` | The spec requires the full hash in `task.toml`. Pinning the SHA guards against a moved tag. |
| Every build step runs in a **fresh `git worktree`** that is removed afterwards | Each attempt starts from an untouched base, so no state leaks between tasks. This also enforces the spec rule that "tasks cannot start from a modified repository". |
| The reference solution is **`git diff` from the worktree**, not LLM-written patch text | Patches written as text by an LLM often fail to apply. The diff is produced by git from edits already proven to make the tests pass, so `git apply` in `solve.sh` succeeds. |
| LLM edits are **search/replace blocks** that must match exactly once, with a path-traversal check | The model cannot write outside the repo, and edits fail loudly instead of landing in the wrong place. |
| All task files are written with **LF line endings** | `test.sh` and `solve.sh` run in Linux containers. CRLF from a Windows host would break them. |
| `task.toml` is validated with **Harbor's own `TaskConfig.model_validate_toml`** | Schema drift is caught at generation time, not when judges run the tasks. |
| `--mode auto` falls back to **blueprints** when no key is set or LLM attempts fail | The pipeline always produces tasks, even without model access or within rate limits. |
| Pipeline packaged as a **Docker image** that uses the host Docker socket | Judges run submissions in a standardized Docker environment. Harbor still needs a Docker daemon for each task environment. |

### Core assumptions

- `pip install -e .` followed by `pytest` passes at the base commit. Our baseline measured 2,356
  passing tests (see `config.py`). Tests matching `pager`, `editor` or `launch` are excluded from
  baseline collection because they depend on an interactive terminal.
- The task container (`python:3.12-slim` plus `git`, `pytest==8.4.1`) matches the conditions
  `grade.py` expects: repository at `/app`, tests uploaded to `/tests`, rewards written to
  `/logs/verifier/`.
- Network access is needed at **image build time** (clone click, pip install). The feature tests
  themselves need no network access and no credentials.

---

## 3. Accuracy & Validation (25%)

### Test integrity (SWE-bench style)

Each package ships `tests/fail_to_pass.json` and `tests/pass_to_pass.json`, following SWE-bench:

- **Fail-to-pass (F2P):** the node IDs of the new feature tests. The generator checks that the whole
  feature test file **fails on the untouched base** and **passes after the reference change**.
  Otherwise the attempt is rejected (`task_generator._generate_from_blueprint` /
  `_generate_with_llm`).
- **Pass-to-pass (P2P):** regression node IDs that pass at the base commit. They come from a
  `pytest -v` run on the clean repository and are sampled evenly across test files, capped at 60 per
  task to keep grading fast.
- Feature tests are **hidden from the agent**. They live in `tests/`, which Harbor uploads to
  `/tests` only at verification time. `grade.py` copies `test_feature_*.py` into `/app/tests`,
  runs the tests, then deletes the copies.

### Reward formula (exactly as in the spec)

`tests/test.sh` runs `tests/grade.py`, which writes `/logs/verifier/reward.txt`:

```
if any P2P test fails          -> reward = 0.0
elif F2P is empty              -> reward = 0.0
elif all F2P tests pass        -> reward = 1.0
else                           -> reward = passed_F2P / total_F2P   (rounded to 6 dp)
```

P2P tests run as a single pytest invocation. Each F2P node runs in its own invocation, so one
crashing test cannot hide the others. A `grade_report.json` with per-test results sits next to the
reward. If grading crashes before writing a reward, Harbor raises `RewardFileNotFoundError` and the
trial reward is **null**. That matches the spec's "null = environmental crash".

### Validation matrix

| Pass | Command (per spec) | Expected | Check in `validator.py` |
| --- | --- | --- | --- |
| Baseline | `harbor run -p <task> -a nop -k 1 -o <out> --no-delete -y` | 0.0 | exit code 0, reward parsed from `result.json` (`verifier_result.rewards.reward`) or `reward.txt`, equals 0.0 |
| Oracle | `harbor run -p <task> -a oracle -k 1 -o <out> --no-delete -y` | 1.0 | same, equals 1.0 |
| Lint | `harbor.lint.lint_task` (Harbor's default rules minus `shared-verifier`, see §8) | no findings | `lint_passed` |

Each pass repeats `--repeat N` times (default 2). A task is accepted only when **every** repeat
meets its expectation (`repeatable_nop_zero`, `repeatable_oracle_one`). This catches flaky tests.
`--local-only` runs the same `grade.py` against a fresh worktree (and applies `solution.patch` for
oracle) when Docker is unavailable. Its results are labelled `mode: local-worktree` in the evidence
and are never presented as Harbor results.

### Mutation testing

nop = 0.0 and oracle = 1.0 do not prove the tests are strong. A test suite that only checks
`import click.Duration` passes oracle and fails nop. The `mutate` command closes this gap. It takes
each task's reference solution, applies deliberately broken variants (mutants) to a fresh worktree,
regrades with the same `grade.py`, and records whether the feature tests **kill** each mutant
(reward < 1.0). The kill rate per task and per mutant goes to `evidence/mutation-report.json` and
`evidence/mutation-report.md`. A mutant that survives points to a missing assertion, which can then
be fixed in the blueprint or flagged for an LLM task. See
[validation-evidence.md](validation-evidence.md#mutation-testing) for how to read the report.

### Current evidence

`evidence/evidence.md` records 8/8 tasks lint-clean, with nop = `0.0, 0.0` and oracle =
`1.0, 1.0` for each, against the full 2,356-test regression list (local-worktree mode, 2 repeats).
Mutation testing kills 199 of 209 mutants (0.952). An earlier Docker Harbor run of the first 3
tasks gave the same rewards. Docker validation of all eight still has to be rerun. Regenerate it with `make validate`. Every new run is
also appended to `evidence/runs.jsonl`.

---

## 4. Meaningful Variation (20%)

The spec requires tasks that "differ in behaviour, rules, or interactions". Rewording does not count.
Variation is enforced at three levels.

### 4.1 Category spread

Every task has a `category` from a fixed list: `types`, `parsing`, `routing`, `formatting`, `termui`,
`testing`, `environment`, `completion`, `context`. The LLM prompt must choose one, and the prompt lists
the slugs already generated so the model moves elsewhere. The committed samples cover eight
different click subsystems, one task per category:

| Task | Category | Subsystem touched | Behaviour added |
| --- | --- | --- | --- |
| `click-duration-param-type` | types | `types.py`, `__init__.py` | New `ParamType` that parses `1h30m`-style strings into `timedelta`, with bounds, sign rules, info dict, shell completion |
| `click-mutually-exclusive-options` | parsing | `core.py` (`Option`, `Command.parse_args`) | Cross-parameter constraint driven by `ParameterSource` (CLI, env and prompt count; default and default_map do not). Raises `UsageError` |
| `click-group-command-aliases` | routing | `core.py`, `decorators.py` (`Group`) | Alias registry with atomic conflict detection. Resolves to the canonical name in `ctx.invoked_subcommand`. Help lists canonical names only |
| `click-help-option-sections` | formatting | `core.py` (`Command.format_options`) | Options grouped into named `--help` sections after `Options:`, in declaration order, hidden options skipped |
| `click-prompt-max-attempts` | termui | `termui.py`, `core.py` | `max_attempts` for `prompt`/`confirm` and `prompt_max_attempts` for options. Aborts after N invalid answers |
| `click-envvar-file-values` | environment | `core.py` (`Option.resolve_envvar_value`) | Opt-in `<NAME>_FILE` secret files with candidate order, newline stripping and readable errors |
| `click-runner-terminal-size` | testing | `testing.py` (`CliRunner`) | Runner-level `(columns, lines)` that patches `shutil.get_terminal_size`, `COLUMNS`/`LINES` and help width, then restores them |
| `click-invoke-parameter-source` | context | `core.py` (`ParameterSource`, `Context.invoke/forward`) | New `ParameterSource.INVOKE`. Programmatic invocation records `INVOKE`, `DEFAULT_MAP`, `DEFAULT` or the forwarded source |

These differ in **behaviour** (value conversion, cross-option validation, command dispatch),
**rules** (unit grammar and bounds; source-aware conflict semantics; namespace collisions), and
**interactions** (`ParamType` protocol and completion; context parameter sources; group resolution
and help listing).

### 4.2 Novelty guard (`novelty.py`)

Every proposal, from the LLM or a blueprint, must pass `check_task_novelty` before any code is built:

| Check | Rule | Rejects |
| --- | --- | --- |
| Upstream symbols | Any `proposed_symbols` entry matching a name exported by `click/__init__.py` (case-insensitive) | Features click already ships |
| Upstream commits | Jaccard(title, commit subject) **≥ 0.70** for any of the last 40 commit subjects at the base | Re-implementing a recent upstream change |
| Slug collision | Same slug already in `tasks/` | Duplicates |
| Prior-task similarity | Jaccard(title + description, existing instruction.md) **≥ 0.55** | Near-duplicates and rewordings of an earlier task |

Jaccard similarity is computed over lower-cased word tokens longer than two characters, with
domain stop words removed (`click`, `command`, `support`, `the`, ...). Without that, every task
would share the same vocabulary.

### 4.3 Upstream verification against future releases

The automated guard only sees the base commit. [upstream-novelty-check.md](upstream-novelty-check.md)
records a manual check of click's `main` branch and changelog (`CHANGES.md`, latest release 8.5.1,
8.6.0 unreleased) for the sample features. None exists upstream. Aliases and mutually
exclusive options were explicitly declined by maintainers (pallets/click #1346, #2342). That
document also lists further feature ideas, each tied to an open click issue and a different
subsystem.

---

## 5. Originality & Engineering (15%)

### Reused components (not reinvented)

| Component | How it is reused |
| --- | --- |
| **Harbor 0.25** `harbor.models.task.config.TaskConfig` | Validates `task.toml` at generation time |
| **Harbor** `harbor.lint.lint_task` + `DEFAULT_RULES` | The same static checks as `harbor lint`, run in-process on every package |
| **Harbor CLI** `harbor run` with the built-in `nop` and `oracle` agents | The validation matrix exactly as the judges run it |
| **git worktrees** | Cheap isolated copies at the base commit for each build, grade and mutant |
| **pytest** (click's own runner and its `runner` fixture from `tests/conftest.py`) | Feature tests are written in click's own test style. Grading uses click's runner, as the spec requires |
| **SWE-bench conventions** | `fail_to_pass.json` / `pass_to_pass.json` and the regression-gated reward |
| **Docker** (`python:3.12-slim`) | Task environments and the pipeline image |

### Engineering choices worth noting

- **Generator–verifier split.** The LLM only *proposes*. Every claim it makes is checked by running
  real tests on the base and on the solution before anything is packaged. A wrong proposal costs one
  retry. It never produces a broken task.
- **Deterministic fallback.** The blueprints are verified with the same worktree pipeline. With no
  key at all, the factory still produces valid, novel tasks (`--mode blueprint`).
- **Key rotation.** `GEMINI_API_KEY`/`GEMMA_API_KEYS` and `OPENAI_API_KEY`/`LLM_API_KEY` accept
  comma-separated keys. The client rotates to the next key on HTTP 429, 500, 502, 503 or 504, which
  keeps it within the event's rate limits.
- **Graded partial credit.** Each F2P node runs on its own, so the reward measures *how much* of the
  feature an agent implemented. This is more useful than pass/fail for comparing agents.

---

## 6. Practical Impact & Clarity (15%)

### Why automated, verified coding-task factories matter

- **Static benchmarks become contaminated.** Public suites such as SWE-bench are built from GitHub
  history that models are trained on. A factory that writes **new** features against a pinned commit
  can produce fresh tasks whenever needed, and the novelty guard plus the upstream check keep the
  reference solutions out of public history.
- **Bug-fix benchmarks miss the main job.** Most agent evaluations use issue and bug-fix data.
  Feature development (designing an API surface from a spec, fitting into existing extension points,
  keeping regressions green) is closer to what coding agents are asked to do.
- **Verification is the expensive part, and here it is automatic.** SWE-bench Verified needed
  human annotators to filter under-specified or broken tasks. This pipeline checks every task
  mechanically: F2P fails on base, F2P passes with the solution, P2P stays green, nop = 0 and
  oracle = 1 in Harbor, and mutants are killed. Human review can focus on instruction quality.
- **Ready to use as a harness.** Packages are standard Harbor tasks, so any Harbor agent (Claude
  Code, Codex CLI, Terminus, and others) can be evaluated on them with `harbor run -a <agent>`. The
  same packages can serve as RL environments, because the reward is graded and deterministic.

### Prior work this design follows

| Source | Lesson applied |
| --- | --- |
| SWE-bench ([arXiv 2310.06770](https://arxiv.org/abs/2310.06770)) | F2P/P2P test lists. A task is valid only if F2P flips and P2P stays green |
| SWE-bench Verified ([OpenAI, 2024](https://openai.com/index/introducing-swe-bench-verified/)) | Many raw tasks were under-specified or had tests checking unstated details. Instructions must state every behaviour the tests check |
| SWE-Gym ([arXiv 2412.21139](https://arxiv.org/abs/2412.21139)) | Executable environments at a pinned commit, with the repo's own runner, make tasks reusable for training as well as evaluation |
| SWE-smith ([arXiv 2504.21798](https://arxiv.org/abs/2504.21798)) | Synthesise tasks at scale by perturbing code and keeping only candidates whose tests break. We use the same "keep only if tests discriminate" filter, applied to features and to mutants |
| Terminal-Bench, "What makes a good task" ([tbench.ai](https://www.tbench.ai/news/writing-a-good-terminal-bench-task)) | Tasks should be realistic, unambiguous and verified by robust tests, without telling the agent how to solve them |

### Clarity of the generated tasks

- `instruction.md` is the only file the agent sees. It specifies the **public API** (names,
  signatures, exports), **behaviour and edge cases**, and **error types**. It does not mention the
  tests or the patch. The LLM prompt forbids that, and the blueprints are written that way.
- Instructions name required exception types and message shapes (e.g. `click.UsageError`, exit code
  2) wherever a test asserts them. This avoids under-specification, the most common reason SWE-bench
  Verified annotators rejected tasks.

---

## 7. Model choices

| Use | Provider / model | Configured by | Default |
| --- | --- | --- | --- |
| Feature proposal and instruction writing (temperature 0.7) | Google Gemini API (`generateContent`, `responseMimeType: application/json`) | `GEMINI_API_KEY` or `GEMMA_API_KEYS`, `HARBOR_GEMINI_MODEL`, `GEMMA_BASE_URL` | `gemini-2.5-flash` |
| Implementation edits and feature tests (temperature 0.2) | same provider | same | same |
| Alternative provider | Any OpenAI-compatible `/chat/completions` endpoint with `response_format: json_object` | `OPENAI_API_KEY` or `LLM_API_KEY`, `HARBOR_OPENAI_MODEL`, `OPENAI_BASE_URL` | `gpt-4o-mini` |

Gemini is checked first. If a Gemini key is set, it wins. Why these defaults: fast, cheap,
JSON-mode-capable models fit an approach that generates and then verifies. Correctness comes from
the verification loop, not from the model, so a larger model mainly raises the acceptance rate.
Any Gemma or OpenAI-compatible model (e.g. a local server via `OPENAI_BASE_URL`) can be swapped in
without code changes.

The sample tasks committed in `tasks/` were produced in **blueprint** mode (`generator_mode =
"blueprint"` in each `task.toml`).

---

## 8. Known limitations and honest failure cases

| Limitation | Effect | Mitigation / status |
| --- | --- | --- |
| **Shared verifier.** Tasks use `verifier.environment_mode = "shared"`. Harbor's default lint rule `shared-verifier` flags this, and the pipeline removes that rule from its in-process lint. | `harbor lint tasks/*/` (Harbor CLI with default rules) reports one `shared-verifier` finding per task. The agent could in principle tamper with `/app/tests` or the Python environment before grading. | Shared mode is needed because the verifier must see the agent's edits in `/app`. A separate verifier does not inherit them unless `/app` is exported as an artifact. Recommended fix: add `[metadata.harbor.lint] ignore = ["shared-verifier"]` to `task.toml` so the Harbor CLI agrees with the pipeline, or move to a separate verifier with `/app` as an artifact. See [harbor-reference.md](harbor-reference.md#deviations). |
| **P2P is a sample** (at most 60 of about 2,356 tests) | A regression outside the sample is not penalised | Sampled evenly across files. Raising `max_regression_tests` trades grading time for coverage. |
| `network_mode = "public"` for the environment | Agent and verifier containers have internet access, though no test needs it | Tests make no network calls. Setting `[verifier] network_mode = "no-network"` is a safe hardening. Agents that call model APIs need network during the agent phase. |
| Task image runs `git clone` of the **whole** click repo, then checks out the base | `.git` in `/app` contains history *after* 8.5.1 (`git log --all`) | No sample feature exists upstream, so nothing leaks today. Recommended: clone with `--depth 1` at the tag, or delete future refs, to rule out contamination for future LLM-proposed features. |
| pytest versions differ: pipeline host (venv, `pytest 9.x`) vs task image (`pytest==8.4.1`) | Parametrised node IDs could in theory format differently | Harbor validation runs inside the task image, so the evidence uses the image's pytest. |
| Novelty uses lexical Jaccard similarity | Two tasks can have different wording but the same behaviour, or similar wording but different behaviour | The category requirement, the slug list in the prompt, and the manual upstream check back it up. Embedding similarity would be the next step. |
| LLM mode acceptance rate | Many LLM proposals fail (edits don't match, tests pass on base, solution fails tests) and are retried up to `3 × count` times | Failed attempts are logged as `[warn] LLM task attempt N skipped: ...`. In `auto` mode, blueprints fill the gap. |
| Agent runs as root (`agent.user` unset) | Harbor's opt-in `root-agent` rule would flag it | Off by default in Harbor 0.25. Acceptable for a code-editing task. |
| Base image tag `python:3.12-slim` is not digest-pinned | Rebuilds over time may get a different patch release | Harbor's `unpinned-image` rule is off by default. Pin by digest for long-term archival. |

Manual fixes and failures seen during development are logged in
[validation-evidence.md](validation-evidence.md#failure-cases-and-manual-fixes).

---

## 9. Tools and models used (mandatory declaration)

| Tool / model | Role |
| --- | --- |
| **Harbor 0.25.0** (`harbor` on PyPI, github.com/harbor-framework/harbor) | Task schema validation, linting, `harbor run` with `nop`/`oracle` agents |
| **Docker** Engine + `docker compose` | Builds task environments and runs every Harbor trial. Also packages the pipeline |
| **pytest** | Click's test runner. Feature, regression and mutation grading |
| **git** (clone, worktree, diff, apply) | Pinning, isolation, patch generation, oracle application |
| **Python 3.12**, `httpx`, `pydantic`, `toml`, `tomllib` | Pipeline runtime and HTTP client |
| **Google Gemini API** (default `gemini-2.5-flash`; any Gemini/Gemma model via `HARBOR_GEMINI_MODEL`) | LLM feature proposal, implementation and tests in `llm`/`auto` mode |
| **OpenAI-compatible API** (default `gpt-4o-mini`; any model via `HARBOR_OPENAI_MODEL` and `OPENAI_BASE_URL`) | Alternative LLM provider |
| **Claude Code** (Anthropic's CLI coding agent, Claude models, including parallel sub-agents) | AI coding assistant used to build the pipeline, blueprints, tests, service, dashboard, Docker packaging and this documentation |
| **pallets/click 8.5.1** (BSD-3-Clause) | Target repository. Its licence is recorded in every `task.toml` |
| **pytest 8.4.1** everywhere | The host venv and the task images use the same pinned version |
| **FastAPI**, **uvicorn**, **aiosqlite**, **orjson**, **httptools**, **pydantic-settings** | Factory HTTP service: run queue, live SSE log streaming, SQLite run history (`src/harbor_pipeline/service/`) |
| **Locust** | Load test of the service at 100 / 250 / 500 / 1000 / 2000 concurrent users (`load-tests/`) |
| **REA (reverse-engineer-anything) CLI 6.10.1** | Release-exposure audit of the built dashboard and service (`docs/security-release-audit.md`) |
| **Playwright** with Chromium | Real-browser checks of every dashboard page: console errors, failed requests, layout at desktop and mobile sizes. The scripts were run locally and are not part of the repository |
| **Next.js 15**, **React 19**, **Tailwind CSS 4**, **Vitest** | Web dashboard (`apps/frontend`, routes `/factory` and `/harbor`) and its unit tests |

If other assistants or models were used during the event, add them here before submission.
