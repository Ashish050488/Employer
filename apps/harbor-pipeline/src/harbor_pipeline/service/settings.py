"""Service configuration loaded from ``FACTORY_*`` environment variables."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

from ..config import DEFAULT_EVIDENCE_DIR, DEFAULT_TASKS_DIR, PIPELINE_ROOT

PIPELINE_SOURCE_DIRECTORY = PIPELINE_ROOT / "src"


class ServiceSettings(BaseSettings):
    """Every tunable of the task factory service. See service/README.md for the env names."""

    model_config = SettingsConfigDict(env_prefix="FACTORY_", extra="ignore", populate_by_name=True)

    api_token: str | None = None
    # localhost and 127.0.0.1 are different browser origins; allow both for the local dashboard.
    cors_origins: str = "http://localhost:3001,http://127.0.0.1:3001"
    # Loopback by default: set FACTORY_HOST=0.0.0.0 (with FACTORY_API_TOKEN) to accept remote clients.
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)

    data_directory: Path = PIPELINE_ROOT / "service-data"
    tasks_directory: Path = DEFAULT_TASKS_DIR
    evidence_directory: Path = DEFAULT_EVIDENCE_DIR

    worker_concurrency: int = Field(default=1, ge=1, le=16)
    maximum_queue_length: int = Field(default=20, ge=1, le=10_000)
    run_timeout_seconds: float = Field(default=4 * 3600, gt=0)
    should_use_fake_pipeline: bool = Field(default=False, validation_alias="FACTORY_USE_FAKE_PIPELINE")
    pipeline_command_json: str | None = Field(default=None, validation_alias="FACTORY_PIPELINE_COMMAND")

    run_rate_limit_burst: int = Field(default=5, ge=1)
    run_rate_limit_per_minute: float = Field(default=12.0, gt=0)

    heartbeat_interval_seconds: float = Field(default=15.0, gt=0)
    subscriber_queue_size: int = Field(default=256, ge=4)
    ring_buffer_size: int = Field(default=1000, ge=10)
    maximum_event_streams: int = Field(default=5000, ge=1)
    finished_channel_retention_seconds: float = Field(default=120.0, ge=0)
    maximum_log_line_characters: int = Field(default=8192, ge=256)

    catalog_refresh_interval_seconds: float = Field(default=5.0, ge=0)
    docker_check_interval_seconds: float = Field(default=60.0, gt=0)
    file_cache_maximum_bytes: int = Field(default=64 * 1024 * 1024, ge=0)
    file_cache_maximum_age_seconds: int = Field(default=60, ge=0)

    log_level: str = "INFO"
    should_log_requests: bool = True
    graceful_shutdown_timeout_seconds: float = Field(default=10.0, ge=0)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def database_path(self) -> Path:
        return self.data_directory / "factory.db"

    @property
    def run_logs_directory(self) -> Path:
        return self.data_directory / "runs"

    def build_pipeline_command(self) -> list[str]:
        """Return the argv prefix used to launch pipeline steps."""
        if self.pipeline_command_json:
            command = json.loads(self.pipeline_command_json)
            if not isinstance(command, list) or not all(isinstance(part, str) for part in command):
                raise ValueError("FACTORY_PIPELINE_COMMAND must be a JSON list of strings")
            return command
        if self.should_use_fake_pipeline:
            return [sys.executable, "-m", "harbor_pipeline.service.fake_pipeline"]
        return [sys.executable, "-m", "harbor_pipeline"]

    def build_pipeline_environment(self) -> dict[str, str]:
        """Environment for pipeline subprocesses: importable source tree, unbuffered UTF-8 output."""
        environment = dict(os.environ)
        existing_python_path = environment.get("PYTHONPATH")
        environment["PYTHONPATH"] = (
            f"{PIPELINE_SOURCE_DIRECTORY}{os.pathsep}{existing_python_path}"
            if existing_python_path
            else str(PIPELINE_SOURCE_DIRECTORY)
        )
        environment["PYTHONUNBUFFERED"] = "1"
        environment["PYTHONIOENCODING"] = "utf-8"
        environment.pop("FACTORY_API_TOKEN", None)
        return environment
