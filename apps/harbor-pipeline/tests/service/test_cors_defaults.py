"""The default CORS list must cover both loopback spellings of the local dashboard."""

from __future__ import annotations

import pytest

from harbor_pipeline.service.settings import ServiceSettings


def test_default_cors_origins_allow_localhost_and_loopback_ip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("FACTORY_CORS_ORIGINS", raising=False)
    origins = ServiceSettings(_env_file=None).cors_origin_list
    assert "http://localhost:3001" in origins
    assert "http://127.0.0.1:3001" in origins
