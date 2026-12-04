"""Configuration and Track 1 repository definitions."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


PIPELINE_ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = PIPELINE_ROOT / ".cache"
DEFAULT_TASKS_DIR = PIPELINE_ROOT / "tasks"
DEFAULT_EVIDENCE_DIR = PIPELINE_ROOT / "evidence"
DEFAULT_JOBS_DIR = PIPELINE_ROOT / "jobs"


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
    install_cmd: str
    test_cmd: str
    docker_base_image: str


# Track 1 permits choosing exactly one of: pallets/click, colinhacks/zod, open-source-parsers/jsoncpp.
# We standardize on pallets/click at release tag 8.5.1 (verified baseline: 2356 passed).
CLICK_FOUNDATION = FoundationConfig(
    slug="click",
    repo="pallets/click",
    repo_url="https://github.com/pallets/click.git",
    language="Python",
    license="BSD-3-Clause",
    default_tag="8.5.1",
    base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
    test_runner="pytest",
    install_cmd="pip install -e .",
    test_cmd="pytest -q",
    docker_base_image="python:3.12-slim",
)

DEFAULT_FOUNDATION = CLICK_FOUNDATION
