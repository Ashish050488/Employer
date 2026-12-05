#!/usr/bin/env bash
# Run any harbor-pipeline command inside the pipeline Docker image, with access to the
# host Docker daemon so `harbor run` can build and start task containers.
#
# Usage: scripts/docker-run.sh [pipeline-args...]     (default: run-all)
#   scripts/docker-run.sh status
#   scripts/docker-run.sh validate --repeat 2 --docker
#
# Env:   IMAGE=harbor-pipeline     image tag (built automatically if missing)
#        DOCKER_SOCKET=/var/run/docker.sock
#        RUN_AS_ROOT=1             skip host uid/gid mapping (Linux only)
#        ENV_FILE=.env             passed via --env-file when it exists (API keys)
set -euo pipefail

PIPELINE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PIPELINE_ROOT"

IMAGE="${IMAGE:-harbor-pipeline}"
DOCKER_SOCKET="${DOCKER_SOCKET:-/var/run/docker.sock}"
ENV_FILE="${ENV_FILE:-.env}"

if ! docker image inspect "$IMAGE" >/dev/null 2>&1; then
  printf '[docker-run] building %s\n' "$IMAGE"
  docker build -t "$IMAGE" "$PIPELINE_ROOT"
fi

if [ "$#" -eq 0 ]; then set -- run-all; fi

# Same-path mount: Harbor bind-mounts trial log dirs, and the HOST daemon resolves those
# paths, so the checkout must have identical absolute paths inside and outside.
RUN_ARGS=(
  --rm
  -v "$DOCKER_SOCKET:/var/run/docker.sock"
  -v "$PIPELINE_ROOT:$PIPELINE_ROOT"
  -w "$PIPELINE_ROOT"
  -e "PYTHONPATH=$PIPELINE_ROOT/src"
  -e "HOME=/tmp/harbor-home"
)
[ -t 1 ] && RUN_ARGS+=(-t)
[ -f "$ENV_FILE" ] && RUN_ARGS+=(--env-file "$ENV_FILE")

if [ "$(uname -s)" = "Linux" ] && [ "${RUN_AS_ROOT:-0}" != "1" ]; then
  SOCKET_GID="$(stat -c '%g' "$DOCKER_SOCKET")"
  RUN_ARGS+=(--user "$(id -u):$(id -g)" --group-add "$SOCKET_GID")
fi

exec docker run "${RUN_ARGS[@]}" "$IMAGE" "$@"
