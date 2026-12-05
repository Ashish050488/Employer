"""Configuration and Track 1 repository definitions."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


PIPELINE_ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = PIPELINE_ROOT / ".cache"
DEFAULT_TASKS_DIR = PIPELINE_ROOT / "tasks"
DEFAULT_EVIDENCE_DIR = PIPELINE_ROOT / "evidence"
DEFAULT_JOBS_DIR = PIPELINE_ROOT / "jobs"
DEFAULT_LOGS_DIR = PIPELINE_ROOT / "logs"

# Single source of truth for the pytest version. It is pinned in the task Docker image
# (packager) and must match the version installed on the host (requirements.txt), so
# the regression list collected on the host matches what runs inside Harbor.
PYTEST_VERSION = "8.4.1"

# Network policy for the Harbor verifier phase. The grader never needs the network, so
# it runs offline by default. Harbor implements non-public modes with an nftables
# egress-control sidecar; set HARBOR_PIPELINE_VERIFIER_NETWORK=public (or pass
# `generate --verifier-network public`) on Docker hosts whose kernel lacks nftables.
VERIFIER_NETWORK_MODE = os.environ.get("HARBOR_PIPELINE_VERIFIER_NETWORK", "no-network")
SUPPORTED_NETWORK_MODES = frozenset({"no-network", "public"})

# Upstream tests excluded from pass_to_pass because they are environment dependent.
# Each entry maps a pytest node-id substring to the documented reason. Everything
# else that passes at base_commit is included (no sampling).
REGRESSION_EXCLUSIONS: dict[str, str] = {}

MAX_LLM_REPAIR_ATTEMPTS = 3
MAX_LLM_SCHEMA_ATTEMPTS = 2


@dataclass(frozen=True)
class FoundationConfig:
    """Pinned upstream open-source foundation configuration for Track 1."""

    slug: str
    repo: str
    repo_url: str
    language: str
    license: str
    default_tag: str
    base_commit: str
    test_runner: str
    install_command: str
    test_command: str
    docker_base_image: str


# Track 1 permits choosing exactly one of: pallets/click, colinhacks/zod, open-source-parsers/jsoncpp.
# We standardize on pallets/click at release tag 8.5.1.
CLICK_FOUNDATION = FoundationConfig(
    slug="click",
    repo="pallets/click",
    repo_url="https://github.com/pallets/click.git",
    language="Python",
    license="BSD-3-Clause",
    default_tag="8.5.1",
    base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
    test_runner="pytest",
    install_command="pip install -e .",
    test_command="pytest -q",
    docker_base_image="python:3.12-slim",
)

DEFAULT_FOUNDATION = CLICK_FOUNDATION


def to_pipeline_relative(path: Path | str) -> str:
    """Return ``path`` relative to the pipeline root (POSIX style) when possible.

    Evidence files must not leak absolute machine paths such as a user's home folder.
    """
    candidate = Path(path)
    try:
        return candidate.resolve().relative_to(PIPELINE_ROOT).as_posix()
    except ValueError:
        return candidate.name
