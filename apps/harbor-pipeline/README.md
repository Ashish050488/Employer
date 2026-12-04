# Harbor Track 1 Task Pipeline (`pallets/click`)

Reusable Track 1 pipeline that generates Harbor `0.25.x` coding task packages from `pallets/click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), builds verified reference patches and `pytest` suites, and runs repeatable `nop` (`0.0`) vs. `oracle` (`1.0`) validation.

## Setup

```powershell
cd apps/harbor-pipeline
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

## Usage

```powershell
# 1. Clone and verify pinned pallets/click commit
.\.venv\Scripts\python -m harbor_pipeline init-base

# 2. Generate 3 diverse Harbor task packages (uses LLM when GEMINI_API_KEY/GEMMA_API_KEYS/OPENAI_API_KEY is set, or blueprints)
.\.venv\Scripts\python -m harbor_pipeline generate --count 3 --mode auto

# 3. Validate all packages (automatically uses Docker + harbor run when Docker is running, or isolated worktrees otherwise)
.\.venv\Scripts\python -m harbor_pipeline validate --repeat 2
```

## Harbor CLI Validation (with Docker running)

```powershell
harbor run -p apps/harbor-pipeline/tasks/click-duration-param-type -a nop -k 1 -o apps/harbor-pipeline/jobs/nop --no-delete -y
harbor run -p apps/harbor-pipeline/tasks/click-duration-param-type -a oracle -k 1 -o apps/harbor-pipeline/jobs/oracle --no-delete -y
```
