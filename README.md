# Task Factory

An automated factory for **Harbor 0.25.x** coding tasks (hackathon Track 1). It reads
[`pallets/click`](https://github.com/pallets/click) at release tag **8.5.1** (commit
`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), generates feature-development task packages
(instruction, reference patch, hidden fail-to-pass tests, pass-to-pass regression list, Docker
environment), and proves each one with Harbor's `nop` agent (expected reward 0.0) and `oracle`
agent (expected reward 1.0), plus mutation testing.

The repository is a small **pnpm + Turborepo** monorepo with three parts:

| Part | Where | What it does |
| --- | --- | --- |
| Pipeline | [`apps/harbor-pipeline`](apps/harbor-pipeline/README.md) | Python CLI: `init-base`, `generate`, `validate`, `mutate`, `run-all`, `status` |
| API service | [`apps/harbor-pipeline/src/harbor_pipeline/service`](apps/harbor-pipeline/src/harbor_pipeline/service/README.md) | FastAPI service on `:8000`: browse tasks, queue pipeline runs, stream run logs over Server-Sent Events |
| Web UI | [`apps/frontend`](apps/frontend) | Next.js 15 app on `:3001`: `/factory` (overview, tasks, runs) and `/harbor` (validation evidence) |

```mermaid
flowchart LR
    UI["/factory UI (Next.js :3001)"] -->|REST + SSE| API["Task Factory API (FastAPI :8000)"]
    API -->|runs| CLI["harbor_pipeline CLI"]
    CLI --> Tasks["tasks/&lt;slug&gt;/ packages"]
    CLI -->|harbor run nop / oracle in Docker| Evidence["evidence/ reports"]
    API -->|reads| Tasks
    API -->|reads| Evidence
```

## Quick start

Prerequisites: Node 20+ with pnpm 10, Python 3.12+, git, and Docker (for Harbor validation).
Full prerequisites and Windows instructions are in the
[pipeline README](apps/harbor-pipeline/README.md#prerequisites).

**1. Pipeline** (generate and validate tasks):

```bash
cd apps/harbor-pipeline
bash scripts/setup.sh && source .venv/bin/activate   # venv, dependencies, pinned click clone
bash scripts/run-all.sh                              # generate, validate (nop/oracle), mutate, status
```

**2. API service:**

```bash
cd apps/harbor-pipeline
export FACTORY_API_TOKEN=change-me                   # optional; unset = open (dev only)
PYTHONPATH=src python -m harbor_pipeline.service     # http://localhost:8000, docs at /docs
# no click clone or Docker? FACTORY_USE_FAKE_PIPELINE=true runs a simulated pipeline
```

**3. Web UI:**

```bash
pnpm install                                         # from the repository root
cp apps/frontend/.env.example apps/frontend/.env.local
pnpm dev:frontend                                    # http://localhost:3001 -> /factory
```

`NEXT_PUBLIC_FACTORY_API_URL` points the UI at the service (default `http://localhost:8000`).
When the service is unreachable, the task pages fall back to reading the committed task packages.

## Checks

```bash
# Web UI (from apps/frontend)
pnpm typecheck && pnpm lint && pnpm test && pnpm build

# Pipeline and service (from apps/harbor-pipeline, venv active)
make test                                            # or: python -m pytest tests -q
harbor lint tasks/*/
```

## Documentation

| Doc | Covers |
| --- | --- |
| [Pipeline README](apps/harbor-pipeline/README.md) | Setup, CLI, Docker image, environment variables, task package layout |
| [Technical explanation](apps/harbor-pipeline/docs/technical-explanation.md) | Architecture, design decisions, models, variation strategy, limitations |
| [Validation evidence](apps/harbor-pipeline/docs/validation-evidence.md) | Reproducing validation and reading [`evidence/evidence.md`](apps/harbor-pipeline/evidence/evidence.md) |
| [Service README](apps/harbor-pipeline/src/harbor_pipeline/service/README.md) | API service configuration and tests |
| [Submission checklist](apps/harbor-pipeline/docs/submission-checklist.md) | Every deliverable mapped to a file or command |
| [Naming conventions](NAMING-CONVENTIONS.md) | Naming rules for this repository |
