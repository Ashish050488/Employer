"""GET /api/v1/health and GET /api/v1/evidence/summary."""

from __future__ import annotations

import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from ... import __version__
from ..api_schemas import Envelope, EvidenceSummary, HealthStatus
from ..cached_json_response import build_cached_json_response
from ..envelope import envelope_response
from ..service_container import get_container

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health", response_model=Envelope[HealthStatus])
async def get_health(request: Request) -> JSONResponse:
    container = get_container(request)
    is_docker_available, docker_checked_at = container.docker_monitor.get_status()
    settings = container.settings
    pipeline_mode = "custom" if settings.pipeline_command_json else ("fake" if settings.should_use_fake_pipeline
                                                                      else "real")
    health = {
        "status": "shutting-down" if container.shutdown_event.is_set() else "ok",
        "version": __version__,
        "dockerAvailable": is_docker_available,
        "dockerCheckedAt": docker_checked_at,
        "queueDepth": container.coordinator.queue.depth,
        "activeRuns": container.coordinator.queue.executing_count,
        "maximumQueueLength": settings.maximum_queue_length,
        "workerConcurrency": settings.worker_concurrency,
        "activeEventStreams": container.event_streams.active_count,
        "peakEventStreams": container.event_streams.peak_count,
        "pipelineMode": pipeline_mode,
        "uptimeSeconds": round(time.monotonic() - container.started_at_monotonic, 1),
    }
    return envelope_response(health, headers={"Cache-Control": "no-store"})


@router.get("/evidence/summary", response_model=Envelope[EvidenceSummary], tags=["evidence"])
async def get_evidence_summary(request: Request) -> Response:
    container = get_container(request)
    evidence = await container.evidence_refresher.get()
    catalog = await container.catalog_refresher.get()

    async def build_envelope() -> dict:
        summary = {**evidence.summary, "catalogTaskCount": len(catalog.ordered_records)}
        return {"data": summary, "meta": {}, "error": None}

    cache_key = ("evidence-summary", catalog.sequence, evidence.version)
    cached_body = await container.response_cache.get_or_build(cache_key, build_envelope)
    return build_cached_json_response(request, cached_body)
