# Task Factory Service

HTTP API that turns the Harbor task pipeline into a multi-user product: browse generated tasks,
queue pipeline runs (`generate`, `validate`, `mutate`, `run-all`), and follow their logs live over
Server-Sent Events.

## Start

```bash
# from apps/harbor-pipeline, with the venv that has harbor 0.25.0
pip install -r requirements.txt            # adds aiosqlite, psutil, locust
export FACTORY_API_TOKEN=change-me         # PowerShell: $env:FACTORY_API_TOKEN="change-me"
PYTHONPATH=src python -m harbor_pipeline.service   # uvicorn on 127.0.0.1:8000, docs at /docs
```

Development without the real pipeline (no click clone, no Docker):

```bash
FACTORY_USE_FAKE_PIPELINE=true PYTHONPATH=src python -m harbor_pipeline.service
```

Tests: `python -m pytest tests/service -q`. Load tests: see `load-tests/results/load-test-report.md`.

## Configuration (`.env.example` entries)

```dotenv
# Bearer token required by POST /api/v1/runs and POST /api/v1/runs/{runId}/cancel.
# Unset = open (development only; a warning is logged at startup).
FACTORY_API_TOKEN=change-me
# Comma-separated allowed browser origins.
FACTORY_CORS_ORIGINS=http://localhost:3001,http://127.0.0.1:3001
# Loopback by default. Bind 0.0.0.0 only behind a firewall/proxy and with FACTORY_API_TOKEN set.
FACTORY_HOST=127.0.0.1
FACTORY_PORT=8000
# Runtime data: SQLite database (factory.db, WAL) and per-run JSONL logs (runs/<runId>.jsonl).
FACTORY_DATA_DIRECTORY=service-data
FACTORY_TASKS_DIRECTORY=tasks
FACTORY_EVIDENCE_DIRECTORY=evidence
# Runs share the click clone and Docker, so they are serialized by default.
FACTORY_WORKER_CONCURRENCY=1
FACTORY_MAXIMUM_QUEUE_LENGTH=20
FACTORY_RUN_TIMEOUT_SECONDS=14400
# true = run harbor_pipeline.service.fake_pipeline instead of the real CLI (tests, load tests, demos).
FACTORY_USE_FAKE_PIPELINE=false
# Optional JSON argv prefix overriding the pipeline command, e.g. ["python","-m","harbor_pipeline"].
FACTORY_PIPELINE_COMMAND=
# Token bucket per client IP for POST /runs.
FACTORY_RUN_RATE_LIMIT_BURST=5
FACTORY_RUN_RATE_LIMIT_PER_MINUTE=12
# Server-Sent Events.
FACTORY_HEARTBEAT_INTERVAL_SECONDS=15
FACTORY_SUBSCRIBER_QUEUE_SIZE=256
FACTORY_RING_BUFFER_SIZE=1000
FACTORY_MAXIMUM_EVENT_STREAMS=5000
FACTORY_FINISHED_CHANNEL_RETENTION_SECONDS=120
FACTORY_MAXIMUM_LOG_LINE_CHARACTERS=8192
# Catalog/evidence change detection interval and file cache.
FACTORY_CATALOG_REFRESH_INTERVAL_SECONDS=5
FACTORY_DOCKER_CHECK_INTERVAL_SECONDS=60
FACTORY_FILE_CACHE_MAXIMUM_BYTES=67108864
FACTORY_FILE_CACHE_MAXIMUM_AGE_SECONDS=60
FACTORY_LOG_LEVEL=INFO
FACTORY_SHOULD_LOG_REQUESTS=true
FACTORY_GRACEFUL_SHUTDOWN_TIMEOUT_SECONDS=10
```

## API

All JSON responses use `{ "data": ..., "meta": {...}, "error": null | {"code", "message", "details"?} }`.
Every response has an `X-Request-ID` header (send your own to correlate); error bodies repeat it in
`meta.requestId`. Task list/detail and evidence summary bodies are cached per catalog version and carry a
strong `ETag` with `Cache-Control: no-cache`, so clients can revalidate with `If-None-Match` (304).

| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/health` | status, version, dockerAvailable, queueDepth, activeRuns (+ queue/stream gauges) |
| GET | `/api/v1/tasks?cursor=&pageSize=&category=&search=` | newest first; `meta: {nextCursor, pageSize, total}`; pageSize 1-100 (default 20) |
| GET | `/api/v1/tasks/{taskSlug}` | summary + instructionMarkdown, taskToml, failToPass, passToPass (first 50), passToPassCount |
| GET | `/api/v1/tasks/{taskSlug}/files/{fileKind}` | `solution-patch`, `feature-tests`, `task-toml`, `dockerfile`, `instruction`; ETag, 304 |
| GET | `/api/v1/tasks/{taskSlug}/archive` | streamed zip |
| GET | `/api/v1/runs?cursor=&pageSize=&status=` | newest first |
| POST | `/api/v1/runs` | `{kind, count?, mode?, repeat?}` -> 202; auth; `Idempotency-Key` |
| GET | `/api/v1/runs/{runId}` | summary + queuePosition, lastEventId, eventsUrl |
| GET | `/api/v1/runs/{runId}/events` | SSE: `log`, `progress`, `status`; `Last-Event-ID` or `?lastEventId=` |
| POST | `/api/v1/runs/{runId}/cancel` | auth; 200 when cancelled, 202 if still stopping, 409 if finished |
| GET | `/api/v1/evidence/summary` | totals, allNopZero/allOracleOne/allLintPassed, mutationKillRate, lastValidatedAt |

Error codes: `UNAUTHORIZED` 401, `VALIDATION_FAILED` 422, `INVALID_CURSOR` 400, `TASK_NOT_FOUND` /
`RUN_NOT_FOUND` / `TASK_FILE_NOT_FOUND` 404, `DUPLICATE_RUN` / `IDEMPOTENCY_KEY_REUSED` /
`RUN_ALREADY_FINISHED` 409 (with the existing run in `data`), `RATE_LIMITED` / `QUEUE_FULL` 429 (with
`Retry-After`), `STREAM_LIMIT_REACHED` 503.

Run failure codes in `resultSummary.errorCode`: `STEP_FAILED`, `RUN_TIMED_OUT`, `RUN_CANCELLED`,
`SERVICE_SHUTDOWN`, `SERVICE_RESTARTED`, `EXECUTION_ERROR`.

## Design

- **Runs** are subprocesses of the pipeline CLI (`python -m harbor_pipeline <step>`). `run-all` runs
  `init-base`, `generate`, `validate`, `mutate` as separate steps so progress is meaningful. Lines of
  the form `[progress] N/M label` update progress within a single-step run.
- **Queue**: bounded FIFO (`FACTORY_MAXIMUM_QUEUE_LENGTH`) drained by `FACTORY_WORKER_CONCURRENCY`
  workers. Identical active runs (same kind + normalized parameters) are rejected with 409.
- **Event fan-out**: every event is appended to `service-data/runs/<runId>.jsonl` first, then kept in
  a bounded in-memory ring and offered to each subscriber's bounded queue. A subscriber that falls
  behind is cut over to a RESYNC marker and catches up from the ring or the log file; the producer
  never waits. Replay reads the log file incrementally in a worker thread.
- **Persistence**: SQLite in WAL mode (`service-data/factory.db`), indexed on `(status, created_at)`.
  On startup, runs left `running` are marked `failed` (`SERVICE_RESTARTED`, with a final `status`
  event appended to their log) and runs left `queued` are re-enqueued.
- **Catalog**: task folders are indexed once into immutable records keyed by slug and re-checked by
  file fingerprint (path, mtime, size) at most every `FACTORY_CATALOG_REFRESH_INTERVAL_SECONDS`,
  in a thread, stale-while-revalidate. List/detail requests never read files. File bodies are cached
  in a bounded LRU keyed by task fingerprint; ETags are content hashes.
- **Shutdown**: on SIGINT/SIGTERM/SIGBREAK, SSE streams end immediately, workers are cancelled and
  each running subprocess tree is terminated (psutil); the run is marked `failed` with
  `SERVICE_SHUTDOWN`.

## Known limitations

- **Single process.** The queue, SSE fan-out and rate limiter live in process memory, so run one
  uvicorn worker. Horizontal scaling needs an external queue and pub/sub (e.g. Redis streams for
  events, a Redis/DB-backed job queue, a shared rate limiter) plus a shared volume or object store for
  the run logs.
- Cancelling on Windows uses `TerminateProcess` (no graceful signal); Docker containers that Harbor
  started may outlive a cancelled run and need `docker` cleanup.
- Auth is a single shared bearer token; there are no per-user identities or quotas beyond per-IP
  rate limiting. Behind a reverse proxy, run uvicorn with `--proxy-headers` semantics or put rate
  limiting at the proxy, because the limiter keys on the socket peer address.
- The web dashboard never ships this token to browsers: its `/api/factory/*` route handlers add it
  on the Next.js server from `FACTORY_API_TOKEN` (no `NEXT_PUBLIC_` prefix). Every proxied write
  therefore comes from the Next server's address and shares one rate-limit bucket, and anyone who
  can reach the dashboard can start runs, so put the dashboard behind its own access control.
- Every response carries `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy` and a
  `frame-ancestors 'none'` CSP; uvicorn's `server` banner is off.
- `mutate` (and therefore `run-all`) requires the pipeline CLI to provide the `mutate` subcommand.
