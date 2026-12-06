# Harbor 0.25.x Reference (as used by this pipeline)

Sources:

- The **`harbor==0.25.0` wheel from PyPI** (`Requires-Python: >=3.12`). The source was read
  directly: `harbor/models/task/config.py`, `harbor/lint/{models,task}.py`, `harbor/cli/{lint,jobs,main}.py`,
  `harbor/verifier/verifier.py`, `harbor/agents/{nop,oracle}.py`, `harbor/environments/docker/`.
- Official docs at <https://docs.harborframework.com> (these track the latest Harbor and may be
  newer than 0.25.0):
  [Task overview](https://docs.harborframework.com/tasks/overview) ·
  [Configuration](https://docs.harborframework.com/tasks/configuration.md) ·
  [Verifier](https://docs.harborframework.com/tasks/verifier) ·
  [Lint](https://docs.harborframework.com/tasks/lint.md) ·
  [Run a job](https://docs.harborframework.com/jobs/run-a-job.md)
- Repository: <https://github.com/harbor-framework/harbor>

Where the docs and the 0.25.0 source differ, the source wins, because 0.25.x is what the spec requires.

---

## 1. Task directory

```
<task>/
├── instruction.md        # required; the prompt given to the agent
├── task.toml             # required; TaskConfig
├── environment/          # Dockerfile (or docker-compose.yaml, ...)
├── solution/solve.sh     # used by the oracle agent (solve.bat on Windows tasks)
└── tests/test.sh         # verifier entry point (test.bat on Windows tasks)
```

- Missing `task.toml` → lint `invalid-task-files` ("Missing task configuration; add task.toml.").
  Missing `instruction.md` → `invalid-task-files`.
- Multi-step tasks use `steps/<name>/...`. Not used here.
- `.harborignore` (gitignore syntax) inside `tests/` or `solution/` excludes local files from uploads
  (docs). Not used here.

## 2. `task.toml` (`TaskConfig`, `schema_version` default `"1.4"`)

| Section | Fields (0.25.0) | Used by this pipeline |
| --- | --- | --- |
| top level | `schema_version`, `task`, `metadata`, `verifier`, `agent`, `environment`, `solution`, `source`, `multi_step_reward_strategy` (`mean`/`final`), `steps`, `artifacts` | `schema_version = "1.4"` |
| `[task]` | `name` (`org/name`, required if section present), `version`, `description`, `authors[] {name, email}`, `keywords[]` | `name = "task-factory/<slug>"`, version, description, keywords, `authors = [{name = "Task Factory Pipeline"}]` |
| `[metadata]` | **free-form** table ("Arbitrary metadata provided by the task author"). `metadata.harbor.lint` is read by the linter | `repo`, `repo_url`, **`base_commit`** (40 chars), `release_tag`, `license`, `language`, `test_runner`, `category`, `difficulty`, `generator_mode`, `tags` |
| `[verifier]` | `timeout_sec` (600), `env`, `user`, `environment_mode` (`shared` \| `separate`), `environment` (nested EnvironmentConfig), `collect[]`, `network_mode`, `allowed_hosts` | `timeout_sec = 900`, `environment_mode = "shared"`, `network_mode = "no-network"` |
| `[agent]` | `timeout_sec`, `user`, `network_mode`, `allowed_hosts` | `timeout_sec = 1800` |
| `[environment]` | `build_timeout_sec` (600), `docker_image`, `os` (`linux`/`windows`), `cpus`, `memory_mb`, `storage_mb`, `gpus`, `gpu_types`, `tpu`, `mcp_servers`, `env`, `skills_dir`, `healthcheck`, `workdir`, **`network_mode`** (default `public`), `allowed_hosts`, `allow_internet` (**deprecated**) | `network_mode = "public"` (image build and agent phase), `build_timeout_sec = 900`, `os = "linux"` |
| `[solution]` | `env` | – |

**`network_mode` values** (`NetworkMode` enum): `"no-network"`, `"public"`, `"allowlist"`.
`allowed_hosts` is valid only with `allowlist`. `environment.network_mode` is the baseline for the
agent and for a shared verifier. `[agent]`/`[verifier].network_mode` are per-phase overrides.
`allow_internet = true/false` maps to `public`/`no-network` and is deprecated.

Unknown keys outside `[metadata]` trigger lint `unknown-config-field`. Pydantic validation errors
trigger `invalid-task-config`.

## 3. Verifier and rewards

- In **shared** mode (the default when no verifier environment is set), the verifier runs in the
  agent's container after the agent finishes. `tests/` is uploaded to `/tests`, and `tests/test.sh`
  runs.
- In **separate** mode, a fresh container runs (a copy of the agent environment, or a dedicated
  image). "The agent's filesystem changes are not inherited". Anything the verifier needs from the
  agent's work must be declared in top-level `artifacts`.
- Reward files: `/logs/verifier/reward.txt` (a single number) or `/logs/verifier/reward.json`
  (labelled metrics). **`reward.json` wins if both exist.** An empty or unparsable file raises
  `RewardFileEmptyError` / `VerifierOutputParseError`. No file raises `RewardFileNotFoundError`. In
  every one of these cases the trial has no reward (null).
- Stale reward files are deleted before verification (`_remove_reward_files`).
- The **exit code of `test.sh` is not the grade**. The reward file is. This pipeline's `test.sh`
  ends with `exit 0` and leaves grading entirely to `grade.py`.
- `result.json` in the job directory carries `verifier_result.rewards.reward`. `validator.py` reads
  that first and falls back to `reward.txt`.

## 4. Built-in `nop` and `oracle` agents

- **`nop`** (`harbor/agents/nop.py`): `setup()` and `run()` both do nothing. The repository stays at
  the base commit, so a correct task gives reward 0.0 (feature tests fail, regressions pass).
- **`oracle`** (`harbor/agents/oracle.py`): uploads `solution/` to the container's solution
  directory (`/solution`) and runs the OS-appropriate `solve.sh`/`solve.bat`. It raises
  `FileNotFoundError` if the script is missing. Here `solve.sh` runs
  `git apply /solution/solution.patch` in `/app`. Expected reward 1.0.

## 5. `harbor run` (alias of `harbor job start`)

The spec's commands: `harbor run -p <task_dir> -a nop|oracle -k 1 -o <out_dir> --no-delete -y`

| Flag | Meaning (0.25.0 source) |
| --- | --- |
| `-p`, `--path` | Local task or dataset directory |
| `-a`, `--agent` | Agent name (`nop`, `oracle`, installed agents) |
| `-k`, `--n-attempts` | Attempts per task |
| `-o`, `--jobs-dir` | Job output directory |
| `--delete/--no-delete` | Whether to delete the environment after completion |
| `-y`, `--yes` | Auto-confirm prompts (diff execution, host env access, sharing) |
| `-n` | Concurrent trials |
| `-e`, `--env` | Environment backend (Docker by default) |

The Docker backend drives **`docker compose`** (`environments/docker/runtime.py`) and bind-mounts
trial log directories into the container. When Harbor itself runs inside a container with the host
socket mounted, those paths are resolved by the host daemon. That is why
`scripts/docker-run.sh` mounts the checkout at the same absolute path.

Other commands: `harbor lint`, `harbor check` (rubric-based quality check), `harbor init`,
`harbor task ...`, `harbor view`.

## 6. Lint rules (`harbor/lint/models.py`, 0.25.0)

| Rule | Default in 0.25.0 | Status of our tasks |
| --- | --- | --- |
| `invalid-task-config` | on | clean |
| `unknown-config-field` | on | clean |
| `invalid-task-files` | on | clean |
| `shared-verifier` | **on** | **flagged** (we set `environment_mode = "shared"`). The pipeline's in-process lint excludes this rule. See Deviations |
| `overlapping-artifacts` | on | clean (no artifacts) |
| `artifact-log-overlap` | on | clean |
| `compose-privileged`, `compose-additional-capabilities`, `compose-writable-bind-mount`, `compose-external-bind-mount`, `compose-symlink-bind-mount` | on | n/a (no compose file) |
| `unpinned-python-dependency` | on | clean (`pytest==8.4.1`; `-e .` is a local path) |
| `verifier-runtime-install` | on (checked for separate verifiers) | n/a |
| `verifier-network-download` | on (checked for separate verifiers) | n/a |
| `agent-image-test-leak` | on | clean (the Dockerfile copies no tests or solution) |
| `root-agent` | off | would flag (no `agent.user`) |
| `unpinned-image` | off | would flag (`python:3.12-slim` is not digest-pinned) |

The current docs also list `unused-harborignore`. That rule is **not in 0.25.0**.

Per-task rule selection is read from `task.toml`:

```toml
[metadata.harbor.lint]
ignore = ["shared-verifier"]
```

Precedence: CLI flags > `task.toml` > `dataset.toml` > defaults. CLI: `harbor lint [--json]
[--ignore R] [--select R|ALL] [--extend-select R|ALL] TASK_DIR...`.

---

## Deviations

How the pipeline output (`tasks/*`, `packager.py`, `validator.py`) differed from Harbor's
defaults or recommendations, and from the hackathon spec, when first reviewed on 2026-12-05.

**Status (2026-12-06):** items 1, 2, 3, 5 and 6 are fixed. Tasks declare
`[metadata.harbor.lint] ignore = ["shared-verifier"]` and `harbor lint tasks/*` exits 0. The
verifier runs with `network_mode = "no-network"`. Task images fetch only the base commit
(`--depth 1`) and drop the remote. Host and image both pin pytest 8.4.1, and `requires-python`
is `>=3.12`. If Docker trials crash because of the egress sidecar Harbor starts for non-public
network modes, regenerate with `generate --overwrite --verifier-network public`. Items 4 and 7
are unchanged by choice.

| # | Deviation | Severity | Recommendation |
| --- | --- | --- | --- |
| 1 | **`shared-verifier` lint finding.** `packager.py` and `validator.py` call `lint_task(..., selected_rules=DEFAULT_RULES - {SHARED_VERIFIER})`, so `evidence.json` reports `lint_passed: true`, but `harbor lint tasks/<slug>` with default rules reports one finding per task. A judge running the Harbor CLI linter sees a disagreement. Confirmed on 2026-12-05 with `harbor 0.25.0`: `harbor lint --json tasks/click-duration-param-type` returns exactly one finding, `shared-verifier`. | Medium | Add `[metadata.harbor.lint] ignore = ["shared-verifier"]` to `build_task_toml`, so the exception is declared in the task and the CLI agrees. Or switch to `environment_mode = "separate"` with `/app` (or a diff of it) declared in `artifacts`. Shared mode is a deliberate choice: the verifier has to grade the agent's edits in `/app`. |
| 2 | **`environment.network_mode = "public"`** for the agent and verifier phases | Low | No test needs network access. The spec puts "tests requiring external network access" out of scope. Adding `[verifier] network_mode = "no-network"` proves this and changes no rewards. Keep the agent phase `public` for agents that call model APIs. |
| 3 | **Full clone in the task image.** `git clone https://github.com/pallets/click.git /app && git checkout <sha>` keeps all upstream refs, so an agent can run `git log --all` to see commits after 8.5.1. | Low today, higher for LLM features | Fetch only the base commit (`git init && git fetch --depth 1 origin <sha> && git checkout FETCH_HEAD`) or delete remote refs after checkout. This removes the contamination path for any future feature that lands upstream later. |
| 4 | **Agent runs as root, image not digest-pinned** | Info | Both rules are off by default in 0.25.0. Optional hardening: `agent.user`, `FROM python:3.12-slim@sha256:...` |
| 5 | **Two pytest versions.** The host venv (`requirements.txt`) uses a different pytest from the task image (`pytest==8.4.1`). F2P and P2P node IDs are collected on the host. | Low | Harbor validation runs inside the task image and passes, which confirms the node IDs resolve there. Pin the same pytest in both places to remove the risk. |
| 6 | **`requires-python = ">=3.11"`** in `pyproject.toml`, but `harbor==0.25.0` requires Python ≥ 3.12 | Low | Raise to `>=3.12`. The docs already say 3.12. |
| 7 | `validator.py` treats a non-zero `harbor run` exit code as a failed expectation even when the reward is correct | Info (stricter than the spec) | Keep it. It surfaces Harbor-level errors. |

Everything else in the spec is satisfied: the five components exist (`instruction.md`, `solution/`,
`tests/` with `fail_to_pass.json`/`pass_to_pass.json`, `environment/Dockerfile`, `task.toml`),
`base_commit` is the full SHA, the licence is recorded, and the reward formula matches.
