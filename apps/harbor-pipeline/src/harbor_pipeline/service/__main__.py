"""Entry point: ``python -m harbor_pipeline.service`` runs uvicorn with one worker.

One worker is deliberate: the run queue and SSE fan-out live in process memory. Scale out by
moving them to an external queue/pub-sub (e.g. Redis) first; see service/README.md.
"""

from __future__ import annotations

import uvicorn

from .application import create_application, get_service_container
from .logging_setup import configure_logging
from .settings import ServiceSettings


class TaskFactoryServer(uvicorn.Server):
    """Ends SSE streams as soon as a shutdown signal arrives instead of waiting for the grace timeout."""

    def __init__(self, config: uvicorn.Config, on_exit_requested) -> None:
        super().__init__(config)
        self._on_exit_requested = on_exit_requested

    def handle_exit(self, sig, frame) -> None:  # noqa: ANN001
        self._on_exit_requested()
        super().handle_exit(sig, frame)


def main() -> None:
    settings = ServiceSettings()
    configure_logging(settings.log_level)
    application = create_application(settings)
    container = get_service_container(application)
    config = uvicorn.Config(
        application,
        host=settings.host,
        port=settings.port,
        loop="asyncio",
        log_config=None,
        access_log=False,
        proxy_headers=False,
        # No `server: uvicorn` banner on responses.
        server_header=False,
        timeout_graceful_shutdown=int(settings.graceful_shutdown_timeout_seconds),
        backlog=4096,
        timeout_keep_alive=30,
    )

    def request_exit() -> None:
        # Signal handlers may run between arbitrary bytecodes; hop onto the loop safely.
        if container.event_loop is not None and not container.event_loop.is_closed():
            container.event_loop.call_soon_threadsafe(container.begin_shutdown)

    TaskFactoryServer(config, request_exit).run()


if __name__ == "__main__":
    main()
