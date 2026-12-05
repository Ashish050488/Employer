"""FastAPI application factory for the task factory service."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import DEFAULT_EXCLUDED_CONTENT_TYPES, GZipMiddleware

from .. import __version__
from .envelope import install_error_handlers
from .request_context_middleware import RequestContextMiddleware
from .security_headers_middleware import SecurityHeadersMiddleware
from .routes import health_routes, run_event_routes, run_routes, task_routes
from .service_container import ServiceContainer, build_service_container
from .settings import ServiceSettings

GZIP_MINIMUM_SIZE_BYTES = 1024
# Starlette defaults to level 9, which costs ~2x the CPU of level 6 for ~2% smaller JSON bodies.
GZIP_COMPRESSION_LEVEL = 6
GZIP_EXCLUDED_CONTENT_TYPES = (*DEFAULT_EXCLUDED_CONTENT_TYPES, "application/zip")


def create_application(settings: ServiceSettings | None = None) -> FastAPI:
    service_settings = settings or ServiceSettings()
    container = build_service_container(service_settings)

    @asynccontextmanager
    async def lifespan(_application: FastAPI) -> AsyncIterator[None]:
        await container.start()
        try:
            yield
        finally:
            await container.stop()

    application = FastAPI(
        title="Harbor Task Factory API",
        version=__version__,
        description=(
            "Browse generated Harbor 0.25.x tasks for pallets/click, queue pipeline runs and stream their logs. "
            "Every JSON response uses the envelope {data, meta, error}."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
    )
    application.state.container = container
    install_error_handlers(application)

    for router_module in (health_routes, task_routes, run_routes, run_event_routes):
        application.include_router(router_module.router)

    # Order: the last added middleware is outermost. Request ids wrap everything, CORS answers
    # preflights before compression, and gzip skips SSE and zip bodies.
    application.add_middleware(
        GZipMiddleware,
        minimum_size=GZIP_MINIMUM_SIZE_BYTES,
        compresslevel=GZIP_COMPRESSION_LEVEL,
        exclude_content_types=GZIP_EXCLUDED_CONTENT_TYPES,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=service_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "Last-Event-ID", "If-None-Match",
                       "X-Request-ID"],
        expose_headers=["ETag", "Retry-After", "X-Request-ID", "Location"],
        max_age=600,
    )
    application.add_middleware(SecurityHeadersMiddleware)
    application.add_middleware(RequestContextMiddleware, should_log_requests=service_settings.should_log_requests)
    return application


def get_service_container(application: FastAPI) -> ServiceContainer:
    return application.state.container
