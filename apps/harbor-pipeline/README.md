# harbor-pipeline: Track 1 Coding Task Factory (`pallets/click`)

An automated factory that reads `pallets/click` at release tag **8.5.1** (commit
`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) and produces **Harbor 0.25.x** feature-development
task packages. Each package contains an instruction, a reference patch, hidden fail-to-pass feature
tests, a pass-to-pass regression list, and a Docker environment. The factory then proves every
package with Harbor's `nop` (expected reward 0.0) and `oracle` (expected reward 1.0) agents, and uses
mutation testing to show the feature tests catch broken implementations.

| Doc | What it covers |
| --- | --- |
| [docs/technical-explanation.md](docs/technical-explanation.md) | Architecture, design decisions, models, variation strategy, limitations, declared tools |
| [docs/validation-evidence.md](docs/validation-evidence.md) | How to reproduce validation and read the evidence files |
| [docs/harbor-reference.md](docs/harbor-reference.md) | Harbor 0.25 task format, lint rules, `harbor run` flags, and where this pipeline deviates |
| [docs/upstream-novelty-check.md](docs/upstream-novelty-check.md) | Evidence that the generated features do not exist upstream in click |
| [docs/submission-checklist.md](docs/submission-checklist.md) | Every spec deliverable and judging criterion mapped to a file or command |
| [docs/demo-video-script.md](docs/demo-video-script.md) | Shot list for the walkthrough video |
| [docs/standalone-repository.md](docs/standalone-repository.md) | Extracting this folder into its own clean repository |

---

## Prerequisites

| Tool | Version | Why |
| --- | --- | --- |
| Docker | Engine running (`docker info` succeeds), with the `docker compose` plugin | Harbor builds each task environment and runs nop/oracle inside containers |
| Python | **3.12 or newer** | `harbor==0.25.0` declares `Requires-Python >=3.12` (its code uses `typing.override`). `pyproject.toml` says `>=3.11`, but 3.11 cannot install Harbor |
| git | any recent version | Clones click, creates isolated worktrees, produces patches |
| Harbor | `harbor==0.25.*` (pinned to 0.25.0 in `requirements.txt`) | Task schema (`TaskConfig`), linter, `harbor run` |
| make (optional) | GNU make | Convenience targets below |

Model API keys are optional. Without a key, `--mode auto` falls back to the verified built-in
blueprints. See [Environment variables](#environment-variables).

---

## Quick start: Linux / macOS (bash)

```bash
cd apps/harbor-pipeline

# 1. venv + dependencies + clone/verify pallets/click at the pinned commit
bash scripts/setup.sh                 # or: make setup
source .venv/bin/activate

# 2. Optional: model keys for LLM-generated tasks
# put the variables from "Environment variables" below into a git-ignored .env, then:
set -a; [ -f .env ] && . ./.env; set +a

# 3. End to end: init-base, generate, validate (Harbor nop/oracle in Docker), mutate, status
bash scripts/run-all.sh               # or: make run-all COUNT=5 REPEAT=2
```

Individual steps:

```bash
python -m harbor_pipeline init-base                         # clone + verify base commit
python -m harbor_pipeline generate --count 8 --mode auto    # auto | llm | blueprint
python -m harbor_pipeline validate --repeat 2 --docker      # Harbor lint + nop/oracle in Docker
python -m harbor_pipeline validate --repeat 2 --local-only  # same grading in git worktrees, no Docker
python -m harbor_pipeline mutate                            # mutation testing -> evidence/mutation-report.{json,md}
python -m harbor_pipeline run-all                           # everything above in one command
python -m harbor_pipeline status                            # Docker / base commit / task inventory
```

Validate one task by hand with the exact commands from the hackathon spec:

```bash
harbor run -p tasks/click-duration-param-type -a nop    -k 1 -o jobs/nop    --no-delete -y   # expect 0.0
harbor run -p tasks/click-duration-param-type -a oracle -k 1 -o jobs/oracle --no-delete -y   # expect 1.0
harbor lint tasks/*/                                                                          # Harbor's linter
```

### make targets

| Target | Does |
| --- | --- |
| `make setup` | `scripts/setup.sh`: venv, dependencies, `init-base` |
| `make generate COUNT=5 MODE=auto` | Generate tasks into `tasks/` |
| `make validate REPEAT=2 JOBS=2` | Harbor lint + nop/oracle in Docker |
| `make validate-local` | Worktree-based grading without Docker |
| `make mutate` | Mutation testing report |
| `make run-all` | `scripts/run-all.sh` (end to end) |
| `make status` | Readiness report |
| `make test` | Pipeline unit tests (`tests/`) |
| `make lint` | `harbor lint tasks/*/` |
| `make harbor-nop TASK=<slug>` / `make harbor-oracle TASK=<slug>` | Raw `harbor run` for one task |
| `make docker-build` / `make docker-run` / `make docker-status` | Run inside the pipeline image |
| `make clean` | Delete `jobs/` and `.cache/` (keeps `tasks/` and `evidence/`) |
| `make serve` | Start the factory HTTP service on http://127.0.0.1:8000 (API docs at `/docs`) |
| `make load-test` | 100 / 250 / 500-user Locust run against the service (fake pipeline, so it measures the service) |

---

## Run inside Docker (standardized environment)

The `Dockerfile` in this folder packages the **pipeline itself**: Python 3.12, git, the pinned
dependencies, and the Docker CLI with the compose plugin. Generated tasks still build their own
`environment/Dockerfile` through the host daemon, so the container needs the host Docker socket.

```bash
cd apps/harbor-pipeline
docker build -t harbor-pipeline .

# Recommended wrapper: mounts the socket, uses a same-path mount, and maps your uid/gid on Linux
bash scripts/docker-run.sh run-all
bash scripts/docker-run.sh status
bash scripts/docker-run.sh validate --repeat 2 --docker
```

The wrapper runs this:

```bash
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$PWD":"$PWD" -w "$PWD" \
  -e PYTHONPATH="$PWD/src" -e HOME=/tmp/harbor-home \
  --env-file .env \
  harbor-pipeline run-all
```

Why mount the checkout at the same path: Harbor starts task containers with `docker compose` and
bind-mounts trial log directories under `jobs/`. The **host** daemon resolves those paths, so they
must exist at the same absolute path inside and outside the pipeline container. Mounting the socket
gives the container control of the host Docker daemon. Do this only on a machine you trust.

Without the socket, the image can still run `status`, `generate`, and `validate --local-only`.

---

## Quick start: Windows (PowerShell)

Docker Desktop must be running with the WSL2 engine. Running under WSL2 with the bash instructions
above is the most faithful option. Native PowerShell also works:

```powershell
cd apps\harbor-pipeline
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install --src .venv\src -r requirements.txt
.\.venv\Scripts\python -m pip install --no-deps -e .

$env:PYTHONPATH = "src"
.\.venv\Scripts\python -m harbor_pipeline init-base
.\.venv\Scripts\python -m harbor_pipeline generate --count 8 --mode auto
.\.venv\Scripts\python -m harbor_pipeline validate --repeat 2 --docker
.\.venv\Scripts\python -m harbor_pipeline mutate
.\.venv\Scripts\python -m harbor_pipeline status

.\.venv\Scripts\harbor run -p tasks\click-duration-param-type -a oracle -k 1 -o jobs\oracle --no-delete -y
```

Task files are always written with LF line endings, so the bash scripts inside the task containers
work on Windows hosts too.

---

## Factory service and dashboard

The pipeline is also exposed as an HTTP service, so people can browse tasks, start runs and watch
them live from the web dashboard (`apps/frontend`, route `/factory`).

```bash
make serve                         # http://127.0.0.1:8000, OpenAPI docs at /docs
cd ../frontend && pnpm dev         # dashboard on http://localhost:3001/factory
```

- Set `FACTORY_API_TOKEN` on both the service and the dashboard server before anyone else can
  reach them. The dashboard sends write requests through a server-side route, so the token never
  reaches the browser.
- Settings, API reference and known limitations: [src/harbor_pipeline/service/README.md](src/harbor_pipeline/service/README.md).
- Load test (500 concurrent users: 0% errors, p95 5 ms): [load-tests/results/load-test-report.md](load-tests/results/load-test-report.md).
- Security review of the dashboard and service, made with the REA tool: [docs/security-release-audit.md](docs/security-release-audit.md).

---

## Environment variables

None are required. Keep keys in your shell or in a git-ignored `.env`, never in source control.

```dotenv
# --- Gemini / Gemma (checked first; if set, this provider is used) ---
GEMINI_API_KEY=            # one key, or a comma-separated list rotated on 429/5xx errors
GEMMA_API_KEYS=            # alternative name for the same comma-separated key list
HARBOR_GEMINI_MODEL=gemini-2.5-flash
GEMMA_BASE_URL=https://generativelanguage.googleapis.com/v1beta

# --- OpenAI-compatible (used only if no Gemini key is set) ---
OPENAI_API_KEY=            # or LLM_API_KEY; comma-separated lists are rotated
HARBOR_OPENAI_MODEL=gpt-4o-mini
OPENAI_BASE_URL=https://api.openai.com/v1
```

| `--mode` | Behaviour |
| --- | --- |
| `auto` (default) | Use the LLM if a key is set, then top up from the verified blueprints |
| `llm` | LLM only. Fails if no key is set |
| `blueprint` | Deterministic built-in blueprints only. No network calls to model APIs |

---

## Layout

```
apps/harbor-pipeline/
├── src/harbor_pipeline/   # cli, config, repo_manager, task_generator, blueprints, llm_client,
│                          # novelty, packager, validator (+ mutation module, see cli)
├── tasks/<slug>/          # generated Harbor task packages (sample outputs, committed)
├── evidence/              # evidence.json/.md, runs.jsonl, mutation-report.json/.md
├── tests/                 # pipeline unit tests
├── docs/                  # technical documentation
├── scripts/               # setup.sh, run-all.sh, docker-run.sh
├── Dockerfile, .dockerignore, Makefile
├── .cache/                # click clone + worktrees (git-ignored)
└── jobs/                  # Harbor job outputs (git-ignored)
```

Task package anatomy (`tasks/click-duration-param-type/`):

```
instruction.md            # the only file the agent sees
task.toml                 # Harbor TaskConfig; [metadata].base_commit = 40-char SHA, license, repo
environment/Dockerfile    # python:3.12-slim, clones click, checks out base_commit, pip install -e .
solution/solution.patch   # reference implementation (git diff)
solution/solve.sh         # oracle: git apply /solution/solution.patch
tests/test.sh             # verifier entry point -> /logs/verifier/reward.txt
tests/grade.py            # runs pass_to_pass, then each fail_to_pass node, and computes the reward
tests/fail_to_pass.json   # SWE-bench-style feature test node IDs
tests/pass_to_pass.json   # regression node IDs that pass at base_commit
tests/test_feature_*.py   # hidden feature tests, copied into /app/tests at grading time
```
