# harbor-pipeline: Linux/macOS helpers. Run `make help` for the list.
SHELL := /usr/bin/env bash

VENV   ?= .venv
PYTHON ?= $(if $(wildcard $(VENV)/bin/python),$(VENV)/bin/python,python3)
HARBOR ?= $(if $(wildcard $(VENV)/bin/harbor),$(VENV)/bin/harbor,harbor)
PIPE    = PYTHONPATH=src $(PYTHON) -m harbor_pipeline

COUNT  ?= 8
MODE   ?= auto
REPEAT ?= 2
JOBS   ?= 1
IMAGE  ?= harbor-pipeline
TASK   ?= click-duration-param-type
# --jobs is only passed when JOBS > 1, so older CLI builds without the flag still work.
JOBS_FLAG = $(if $(filter-out 1,$(JOBS)),--jobs $(JOBS))

.DEFAULT_GOAL := help
.PHONY: help setup init-base generate validate validate-local mutate run-all status test lint serve load-test \
        harbor-nop harbor-oracle docker-build docker-run docker-status clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv, install deps (harbor 0.25.x), clone pallets/click base commit
	PYTHON=$(or $(SETUP_PYTHON),python3) VENV_DIR=$(VENV) bash scripts/setup.sh

init-base: ## Clone + verify pallets/click at the pinned commit
	$(PIPE) init-base

generate: ## Generate COUNT tasks (MODE=auto|llm|blueprint)
	$(PIPE) generate --count $(COUNT) --mode $(MODE)

validate: ## Harbor lint + nop/oracle matrix via Docker (REPEAT trials, JOBS workers)
	$(PIPE) validate --repeat $(REPEAT) --docker $(JOBS_FLAG)

validate-local: ## Same matrix in local git worktrees (no Docker)
	$(PIPE) validate --repeat $(REPEAT) --local-only

mutate: ## Mutation testing of the reference solutions -> evidence/mutation-report.*
	$(PIPE) mutate

run-all: ## End-to-end: init-base, generate, validate, mutate, status
	PYTHON=$(PYTHON) COUNT=$(COUNT) MODE=$(MODE) REPEAT=$(REPEAT) JOBS=$(JOBS) bash scripts/run-all.sh

status: ## Show Docker / base commit / task readiness
	$(PIPE) status

test: ## Unit tests for the pipeline itself
	PYTHONPATH=src $(PYTHON) -m pytest -q tests

lint: ## Harbor's own linter over every task package (default rules)
	$(HARBOR) lint tasks/*/

serve: ## Start the factory HTTP service on 127.0.0.1:8000 (docs at /docs)
	PYTHONPATH=src $(PYTHON) -m harbor_pipeline.service

load-test: ## Locust load test of the service at 100, 250 and 500 users
	PYTHONPATH=src $(PYTHON) load-tests/run_load_test.py --label local --users 100 250 500 --duration-seconds 150

harbor-nop: ## Raw Harbor nop pass for TASK (expect reward 0.0)
	$(HARBOR) run -p tasks/$(TASK) -a nop -k 1 -o jobs/manual-$(TASK)-nop --no-delete -y

harbor-oracle: ## Raw Harbor oracle pass for TASK (expect reward 1.0)
	$(HARBOR) run -p tasks/$(TASK) -a oracle -k 1 -o jobs/manual-$(TASK)-oracle --no-delete -y

docker-build: ## Build the pipeline image
	docker build -t $(IMAGE) .

docker-run: docker-build ## run-all inside the pipeline image (mounts /var/run/docker.sock)
	IMAGE=$(IMAGE) bash scripts/docker-run.sh run-all

docker-status: docker-build ## status inside the pipeline image
	IMAGE=$(IMAGE) bash scripts/docker-run.sh status

clean: ## Remove Harbor job outputs and the git worktree cache (keeps tasks/ and evidence/)
	rm -rf jobs .cache
