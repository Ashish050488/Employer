#!/usr/bin/env bash
# End-to-end factory run: init-base -> generate -> validate (nop/oracle via Harbor) -> mutate -> status.
# Usage: scripts/run-all.sh
# Env:   COUNT=8          number of tasks to generate (8 = every blueprint)
#        MODE=auto        auto | llm | blueprint
#        REPEAT=2         nop/oracle trials per task
#        JOBS=1           parallel validation workers (if the CLI supports --jobs)
#        VALIDATE_FLAGS=  extra flags for validate, e.g. "--local-only" or "--docker"
#        PYTHON=          interpreter (default: .venv/bin/python if present, else python3)
set -euo pipefail

PIPELINE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PIPELINE_ROOT"

COUNT="${COUNT:-8}"
MODE="${MODE:-auto}"
REPEAT="${REPEAT:-2}"
JOBS="${JOBS:-1}"
VALIDATE_FLAGS="${VALIDATE_FLAGS:-}"

if [ -z "${PYTHON:-}" ]; then
  if [ -x .venv/bin/python ]; then PYTHON=.venv/bin/python; else PYTHON=python3; fi
fi
# Allow running straight from a checkout (e.g. inside the pipeline Docker image).
export PYTHONPATH="$PIPELINE_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
# Make the venv's harbor CLI visible to the validator.
export PATH="$(dirname "$PYTHON"):$PATH"

PIPE=("$PYTHON" -m harbor_pipeline)
HELP="$("${PIPE[@]}" --help 2>&1 || true)"
has_command() { printf '%s' "$HELP" | grep -qE "(^|[{,[:space:]])$1([,}[:space:]]|$)"; }
VALIDATE_HELP="$("${PIPE[@]}" validate --help 2>&1 || true)"

log() { printf '\n[run-all] %s\n' "$*"; }

if has_command run-all; then
  log "Using built-in 'run-all' command"
  RUN_ALL_HELP="$("${PIPE[@]}" run-all --help 2>&1 || true)"
  ARGS=(run-all)
  # Pass only the flags this build of run-all actually accepts.
  for pair in "--count:$COUNT" "--mode:$MODE" "--repeat:$REPEAT" "--jobs:$JOBS"; do
    flag="${pair%%:*}"; value="${pair#*:}"
    if printf '%s' "$RUN_ALL_HELP" | grep -q -- "$flag"; then ARGS+=("$flag" "$value"); fi
  done
  # shellcheck disable=SC2206
  exec "${PIPE[@]}" "${ARGS[@]}" $VALIDATE_FLAGS
fi

log "Step 1/5: init-base"
"${PIPE[@]}" init-base

log "Step 2/5: generate --count $COUNT --mode $MODE"
"${PIPE[@]}" generate --count "$COUNT" --mode "$MODE"

log "Step 3/5: validate --repeat $REPEAT $VALIDATE_FLAGS"
VALIDATE_ARGS=(validate --repeat "$REPEAT")
if printf '%s' "$VALIDATE_HELP" | grep -q -- '--jobs'; then VALIDATE_ARGS+=(--jobs "$JOBS"); fi
# shellcheck disable=SC2206
"${PIPE[@]}" "${VALIDATE_ARGS[@]}" $VALIDATE_FLAGS

if has_command mutate; then
  log "Step 4/5: mutate"
  "${PIPE[@]}" mutate
else
  log "Step 4/5: mutate (skipped: command not available in this build)"
fi

log "Step 5/5: status"
"${PIPE[@]}" status
