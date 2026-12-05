# Standardized runtime for the harbor-pipeline task factory itself.
#
# This image runs the PIPELINE (generate / validate / mutate / run-all). The
# generated tasks bring their own environment/Dockerfile, which Harbor builds
# through the host Docker daemon. To let `harbor run` reach that daemon, mount
# the host socket and mount the pipeline checkout at the SAME absolute path it
# has on the host (Harbor bind-mounts trial log directories, and bind-mount
# paths are resolved by the host daemon, not inside this container):
#
#   docker build -t harbor-pipeline .
#   docker run --rm \
#     -v /var/run/docker.sock:/var/run/docker.sock \
#     -v "$PWD":"$PWD" -w "$PWD" -e PYTHONPATH="$PWD/src" \
#     harbor-pipeline run-all
#
# scripts/docker-run.sh wraps exactly this (plus user/group mapping on Linux).

# Static docker CLI + compose/buildx plugins (Harbor shells out to `docker compose`).
FROM docker:27.3.1-cli AS docker-cli

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONPATH=/opt/harbor-pipeline/src

RUN apt-get update \
    && apt-get install -y --no-install-recommends git ca-certificates make \
    && rm -rf /var/lib/apt/lists/* \
    # The checkout is usually bind-mounted and owned by a different uid.
    && git config --system --add safe.directory '*'

COPY --from=docker-cli /usr/local/bin/docker /usr/local/bin/docker
COPY --from=docker-cli /usr/local/libexec/docker/cli-plugins /usr/local/libexec/docker/cli-plugins

WORKDIR /opt/harbor-pipeline

# Dependencies first for layer caching. `--src` keeps any editable VCS
# requirement out of ./src, which holds the pipeline package.
COPY requirements.txt pyproject.toml ./
RUN pip install --src /opt/vendor -r requirements.txt

COPY src ./src
COPY tests ./tests
COPY scripts ./scripts
COPY Makefile README.md ./
RUN pip install --no-deps -e . \
    && harbor --version \
    && docker --version \
    && docker compose version

ENTRYPOINT ["python", "-m", "harbor_pipeline"]
CMD ["status"]
