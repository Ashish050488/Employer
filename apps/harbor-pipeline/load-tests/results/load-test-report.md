# Task Factory Service — Load Test Report

Date: 2026-12-05. All numbers below come from real headless Locust runs against the service; raw
Locust CSVs (`<label>-<users>-users_stats.csv`, `_stats_history.csv`, `_failures.csv`) and per-stage
JSON summaries (`<label>-summary.json`) are in this folder.

## Setup

| Item | Value |
|---|---|
| Machine | Windows 11, Intel i5-1240P (12 cores / 16 threads), 15.7 GB RAM; Locust and the service on the same host |
| Service | `python -m harbor_pipeline.service`: one uvicorn worker, default asyncio Proactor loop (uvloop is unavailable on Windows), Python 3.13 |
| Production settings | bearer token on, structured JSON request logging on (to a file), gzip on, queue 20, worker concurrency 1, rate limit 5 burst + 12/min per IP |
| Pipeline | `FACTORY_USE_FAKE_PIPELINE=true`: each run step prints 300 lines at 0.2 s (60 s per step), so runs are always active and SSE streams carry live logs. This measures the service, not click/Docker |
| Catalog | 600 synthetic tasks (clones of the 6 real task folders, `build_synthetic_catalog.py`) plus the real `evidence/` (evidence.json and mutation-report.json) |
| Ramp | 50 users/s; each stage runs 150 s (stress stages 120 s) on a freshly started server with an empty database |
| Think time | 1–3 s per user (2–5 s for submitters) |

User mix (`locustfile.py`, Locust user weights):

| Share | User | What it does |
|---:|---|---|
| 60% | TaskBrowsingUser | `GET /tasks` with random pageSize (10/20/50), 40% category filter, 25% search, follows `nextCursor` for 1–3 pages |
| 20% | TaskDetailUser | `GET /tasks/{slug}`, then 1–3 file kinds, revalidating with `If-None-Match` (200 and 304 are success) |
| 10% | MonitoringUser | evidence summary, health, run list |
| 8% | RunStreamWatcherUser | picks an active run and holds its SSE stream for 30–60 s (latency = time to response headers) |
| 2% | RunSubmitterUser | `POST /runs` with random bodies; 202, 409 and 429 count as success (correct backpressure) |

Reproduce:

```bash
python load-tests/build_synthetic_catalog.py --count 600
python load-tests/run_load_test.py --label optimized --users 100 250 500 --duration-seconds 150
python load-tests/summarize_results.py baseline optimized stress
```

## Results: before and after fixes

### Before (label `baseline`)

| Users | Requests | Requests/s | Error rate | p50 ms | p95 ms | p99 ms | Peak SSE streams | Peak RSS MB | Avg / peak server CPU % |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 12444 | 80.7 | 0.00% | 4 | 53 | 190 | 8 | 87.1 | 29.5 / 80.9 |
| 250 | 31152 | 201.9 | 0.00% | 4 | 16 | 34 | 20 | 101.9 | 42.7 / 119.6 |
| 500 | 58635 | 379.2 | 0.00% | 14 | 230 | 630 | 40 | 123.1 | 80.7 / 131.2 |

Key endpoints at 500 users: task list p95 220 / p99 600 ms, task detail p95 210 / p99 650 ms, files p95
230 / p99 620 ms, run list p95 1300 / p99 2800 ms. This was under the 300 ms target, but with little
headroom: the event loop was busy about 80% of the time, so every endpoint, including `/health`, queued
behind it.

### After (label `optimized`)

| Users | Requests | Requests/s | Error rate | p50 ms | p95 ms | p99 ms | Peak SSE streams | Peak RSS MB | Avg / peak server CPU % |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 100 | 12669 | 82.0 | 0.00% | 1 | 2 | 9 | 8 | 100.2 | 7.2 / 28.1 |
| 250 | 31089 | 201.1 | 0.00% | 2 | 6 | 14 | 20 | 127.3 | 24.4 / 57.7 |
| 500 | 61541 | 398.8 | 0.00% | 2 | 5 | 17 | 40 | 150.4 | 25.1 / 70.3 |

Per endpoint at 500 users (after):

| Endpoint | Requests | Failures | p50 ms | p95 ms | p99 ms | Requests/s |
|---|---:|---:|---:|---:|---:|---:|
| GET /tasks (list) | 35418 | 0 | 2 | 5 | 15 | 229.5 |
| GET /tasks/[slug] | 7265 | 0 | 2 | 5 | 90 | 47.1 |
| GET /tasks/[slug]/files/[kind] | 14547 | 0 | 1 | 5 | 14 | 94.3 |
| GET /evidence/summary | 1786 | 0 | 2 | 5 | 23 | 11.6 |
| GET /health | 1236 | 0 | 2 | 5 | 21 | 8.0 |
| GET /runs (list) | 747 | 0 | 4 | 44 | 58 | 4.8 |
| GET /runs/[id]/events (SSE connect) | 128 | 0 | 1 | 16 | 49 | 0.8 |
| POST /runs | 414 | 0 | 2 | 6 | 25 | 2.7 |

`POST /runs` outcomes at 500 users (from the server's access log): 7 × 202, 27 × 409 `DUPLICATE_RUN`,
380 × 429 (rate limit, since all Locust clients share one IP). The baseline run had a similar mix: 8 /
26 / 380. No 5xx responses and no ERROR log lines in any stage. Peak concurrent SSE streams equals the
number of stream-watcher users (8% of users). Graceful shutdown (CTRL_BREAK) took under 1 s in every
stage: streams closed, the running fake run was terminated and recorded as `failed` /
`SERVICE_SHUTDOWN`.

The p99 of 90 ms on task detail is the first request after each catalog refresh (a cache miss that
builds and encodes the detail). p95 stays at 5 ms.

### Stress: finding the ceiling (label `stress`, after fixes)

| Users | Requests | Requests/s | Error rate | p50 ms | p95 ms | p99 ms | Peak SSE streams | Peak RSS MB | Avg / peak server CPU % |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1000 | 93855 | 752.9 | 0.00% | 2 | 6 | 21 | 80 | 181.1 | 35.6 / 72.5 |
| 2000 | 170311 | 1363.4 | 0.00% | 3 | 14 | 38 | 160 | 259.2 | 63.3 / 97.1 |

At 2000 users (about 1,360 requests/s) the single service process averages 63% of one core and peaks
at 97%. Task list p95 is 14 ms. The hard limit is that core: with this traffic mix it saturates at
about 2,000 requests/s (roughly 3,000 concurrent users at this think time). Past that point, latency
grows with event-loop queueing.

## What was profiled and fixed

Profiled with cProfile inside the server process under 500 users (py-spy could not attach on this
Windows host). Over 66 s the event loop was idle only ~20 s. The rest was spread across:

1. **HTTP parsing in pure-Python h11** (~5 s): installed `httptools`, which uvicorn uses automatically.
2. **JSON encoding with the stdlib** (1.7 s in `iterencode` alone): moved to `orjson`.
3. **Gzip at level 9** (Starlette's default; ~1.8 s in zlib): level 6 for dynamic responses.
4. **Re-encoding identical catalog responses**: task list, task detail and evidence summary are pure
   functions of (query, catalog snapshot, evidence snapshot). They are now encoded once, with a
   pre-gzipped variant and a strong ETag, in a bounded LRU keyed by those versions
   (`cached_json_response.py`). Repeat requests skip JSON and gzip entirely, and clients get 304s on
   `If-None-Match`. This required dropping `requestId` from success-body `meta`; the `X-Request-ID`
   header and error bodies still carry it.
5. **Catalog change detection** re-fingerprinted all 600 task folders every 5 s (~210 ms of directory
   scans per pass). Each pass now lists the folder, so new and removed tasks appear immediately, and
   re-fingerprints a rotating window of 100 tasks.
6. **Run list p95 of 1.3 s**: reads shared aiosqlite's single connection thread with progress writes.
   A separate read-only connection (WAL allows concurrent readers) brought it to 44 ms.

Result at 500 users: task list p95 220 → 5 ms, p99 600 → 15 ms; server CPU 81% → 25% of one core.

## Known limitations

- **Single process by design.** The run queue, SSE fan-out and rate limiter are in-process, so uvicorn
  must run one worker. `--workers N` would split queues and lose cross-worker event delivery.
  Horizontal scaling needs an external job queue and pub/sub (e.g. Redis streams for run events, a
  Redis- or database-backed queue, a shared token bucket) and shared storage for run logs. The
  measured single-core ceiling is about 2,000 requests/s for this mix.
- **Load generator on the same host.** Locust and the service shared the CPU, so absolute latencies
  include contention. Locust did not report CPU saturation in any stage.
- **SSE latency** is time to response headers. The stream then stays open for 30–60 s; no stream was
  dropped in any stage (`*_failures.csv` is empty).
- **Synthetic catalog.** The 600 tasks are clones of 6 real ones. Response sizes are realistic, but
  search and filter selectivity follow the cloned categories.
- **Fake pipeline.** Real `generate`, `validate` and `mutate` runs are serialized (worker concurrency
  1) and limited by click/Docker, not by the service. With the real pipeline, queue depth and 429
  `QUEUE_FULL` become the visible backpressure.
