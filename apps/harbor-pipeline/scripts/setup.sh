#!/usr/bin/env bash
# Create the pipeline virtualenv, install dependencies, and pin the pallets/click base commit.
# Usage: scripts/setup.sh            (from apps/harbor-pipeline, or any directory)
# Env:   PYTHON=python3.12           interpreter to build the venv with (default: python3; must be >= 3.12)
#        VENV_DIR=.venv              venv location relative to the pipeline root
#        SKIP_INIT_BASE=1            skip cloning/verifying pallets/click
set -euo pipefail

PIPELINE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PIPELINE_ROOT"

PYTHON="${PYTHON:-python3}"
VENV_DIR="${VENV_DIR:-.venv}"

log() { printf '[setup] %s\n' "$*"; }
fail() { printf '[setup] ERROR: %s\n' "$*" >&2; exit 1; }

command -v "$PYTHON" >/dev/null 2>&1 || fail "$PYTHON not found (Python >= 3.12 required)."
"$PYTHON" - <<'PY' || fail "Python >= 3.12 is required (harbor==0.25.0 declares Requires-Python >=3.12)."
import sys
sys.exit(0 if sys.version_info >= (3, 12) else 1)
PY
command -v git >/dev/null 2>&1 || fail "git is required."

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  log "Docker daemon reachable."
else
  log "WARNING: Docker daemon not reachable. 'validate --docker' and 'run-all' need it;"
  log "         'validate --local-only' still works without Docker."
fi

if [ ! -d "$VENV_DIR" ]; then
  log "Creating virtualenv in $VENV_DIR"
  "$PYTHON" -m venv "$VENV_DIR"
fi
VENV_PY="$VENV_DIR/bin/python"
[ -x "$VENV_PY" ] || fail "virtualenv python not found at $VENV_PY"

log "Installing dependencies"
"$VENV_PY" -m pip install --upgrade pip >/dev/null
"$VENV_PY" -m pip install --src "$VENV_DIR/src" -r requirements.txt
"$VENV_PY" -m pip install --no-deps -e .

HARBOR_BIN="$VENV_DIR/bin/harbor"
if [ -x "$HARBOR_BIN" ]; then
  log "Harbor: $("$HARBOR_BIN" --version 2>/dev/null || echo unknown)"
else
  fail "harbor CLI not installed in the venv (expected harbor==0.25.*)."
fi

if [ "${SKIP_INIT_BASE:-0}" != "1" ]; then
  log "Cloning and verifying pallets/click base commit"
  "$VENV_PY" -m harbor_pipeline init-base
fi

log "Done. Activate with: source $VENV_DIR/bin/activate"
