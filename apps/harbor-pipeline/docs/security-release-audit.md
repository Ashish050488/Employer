# Security release audit: Task Factory web product

Date: 6 Dec 2026. Scope: the `/factory` dashboard (`apps/frontend`, Next.js 15.5.23) and the Task
Factory API (`apps/harbor-pipeline/src/harbor_pipeline/service`, FastAPI on uvicorn).

Method: a production build of the frontend was audited as a shipped artifact with REA
(reverse-engineer-anything) **v6.10.1** (`rea` CLI, `rea-agents` package). The running API was probed
from outside the way an anonymous client would see it. No load tests and no destructive calls were
made. Write endpoints were probed only with bodies that fail validation and with a run id that does not
exist, so nothing was queued or cancelled.

Every finding is marked **observed** (seen directly in an artifact or a response) or **inferred**
(a conclusion drawn from observations). REA Evidence IDs are quoted where REA produced the evidence.

## 1. How the build was produced

The dev server on port 3001 uses the same `.next` directory, so the build ran on a copy:
`apps/frontend` without `node_modules` and `.next`, with `node_modules` junction-linked and
`.env.local` copied in. The copy had to live on the `D:` drive. From a `C:` scratch folder, webpack
cannot express the pnpm store path (`D:\Employer\node_modules\.pnpm\…`) as a relative import, and
`next build` fails with `Module not found: './D:/Employer/…'`. The standalone trace-copy step fails
with `EPERM` (Windows symlink privilege), but `.next/static` and `.next/server` are complete at that
point.

To test whether a write token reaches the browser, the copy's `.env.local` was given a canary
`NEXT_PUBLIC_FACTORY_API_TOKEN=REA_CANARY_TOKEN_7f3c9e2a`. The after-fix build also had a server-only
canary, `FACTORY_API_TOKEN=REA_CANARY_SERVER_TOKEN_51d0b8`. Neither value is real.

## 2. Commands run

```text
rea --version                                                     # 6.10.1
rea audit-release-exposure <build>\.next\static --json
rea audit-release-exposure <build>\.next\server --json
rea audit-release-exposure <build>\.next        --json
rea analyze-javascript-application <build>\.next\static --detail summary \
    --evidence_output <out>\js-bundle.json --json
rea inspect-analysis-view <query.json> --evidence-bundle <out>\js-bundle.json --json
    # query: {"source":{"kind":"retained-evidence","evidence_id":"<parent>"},
    #         "view":{"kind":"javascript-routes","collection":"routes","fields":["path","confidence"],"limit":100}}
```

All commands completed (exit 0). REA's MCP tools were not loaded in this session, so the CLI was used.
REA's `inspect-analysis-view` accepts only the `modules` collection and the `javascript-routes` view
for JavaScript evidence (`sections` and `symbols` are for binary layouts).

REA results were corroborated with plain `grep`/`find` on the same build output (canary strings,
`.map` files, URLs, legacy names, chunk sizes) and with `curl` against the live API.

## 3. REA evidence

| Run | Target | Evidence ID | Result |
|---|---|---|---|
| Before | `.next/static` | `ev_2f1d31b46fe31b3d84c8343a70dc69e881a20a7985c183b62bd73842571fa2e8` | exposed 0, not_observed 3, unknown 6 |
| Before | `.next/server` | `ev_53759251d720d32521570caaefa6335fd365d4b21cced576850086649ad9710b` | exposed 0, not_observed 2, unknown 7 |
| Before | `.next` | `ev_da60fe105b944c5f67f4ede8f99267bab87b81b58a7b165d1e84286713da553b` | exposed 0, not_observed 2, unknown 7 |
| Before | JS app graph (summary view / parent) | `ev_cebaf4f78c89d5b7e8e42f83c975f8fda4affbdac45aab331abb28fa7e52ad35` / `ev_bbe35f922344b154062e9bdca45d04bcd4942b9cd0ca3e47d6e64315dc734a2b` | 33 JS files, 0 parse failures, 369 modules |
| Before | JS route inventory | `ev_25a2468d5537f710b56581e3cdde694f65d3642f62f9e48109701bc8780faa0f` | 6 route candidates, all `/factory*` and `/harbor` |
| After | `.next/static` | `ev_396942de12f6b269714aaf537521a3369469ba6e630ce3fa3734f622b875a416` | exposed 0, not_observed 3, unknown 6 |
| After | `.next/server` | `ev_889a73d6ee1a85ed1cf3fd64065971b81356e5730ccaa0351527c8d83daa70ea` | exposed 0, not_observed 2, unknown 7 |
| After | `.next` | `ev_b41a9da5d4460315414b9e4d28ba1e63f380785eb2bbf0685dbc4dc9cae1a8f3` | exposed 0, not_observed 2, unknown 7 |
| After | JS app graph (summary view / parent) | `ev_a4ed2dc84133086a9aa786a5c1ee99d415e696b7d8f8cd55ab184ba3c227977d` / `ev_5993a03183734c27d4c7e42a4b0fe677f475c8f7e97cf8495e613583c1930f6d` | 35 JS files, 0 parse failures, 369 modules |
| After | JS route inventory | `ev_22873f2370bb20b198efbe2a2a576284d0352202a58207562edfcc7fa2a48e65` | same 6 route candidates |

How to read REA's statuses here:

- `text.credential_markers` was **not_observed** on `.next/static` (34 members scanned before, 36
  after). REA's rules match *provider-prefixed* credentials only, so a plain bearer string is outside
  what this check can see. A clean result here does **not** clear the token issue. The canary grep in
  F1 is what established it. On `.next/server` and `.next`, the status is `unknown` because one and four
  members exceeded the per-member text allowance. Those members are the large prerendered
  `/harbor` HTML/RSC payloads and the build manifests.
- `javascript.source_maps` was **unknown** on every target, with `embedded: 0` and 1, 20 and 22
  `skipped`. REA treats a `sourceMappingURL`-like string it cannot resolve as skipped. The only such
  text in the output is a regex inside Next's own server chunk (`server/chunks/639.js`, which strips
  `sourceMappingURL` comments from inline styles). No `.map` file exists anywhere in the build
  (observed with `find`), and `productionBrowserSourceMaps` is `false` in `required-server-files.json`.
- Electron, native, Go, Rust and Android checks are `not_applicable`/`not_assessed` for a web build.

## 4. Findings and fixes

| # | Severity | Finding | Status |
|---|---|---|---|
| F1 | **High** | Write token baked into public client JS and prerendered HTML | Fixed |
| F2 | **High** | Live API accepts writes without a token and listens on all interfaces by default | Fixed in code (default bind); token is an operator setting |
| F3 | Low | Missing browser security headers; `X-Powered-By: Next.js` and `server: uvicorn` banners | Fixed |
| F4 | Info | Source maps | Not shipped (confirmed); setting pinned |
| F5 | Info | Internal URLs / paths in output | Acceptable; see residual risks |
| F6 | Info | Leftover JobMesh code | None in build; one test fixture renamed |
| F7 | Info | Bundle weight per route | No outliers |
| F8 | Info | API information leaks, CORS | None found |

### F1: write token inlined into client bundles (High, observed)

`useFactoryToken.ts` seeded the token from `process.env.NEXT_PUBLIC_FACTORY_API_TOKEN`. Next inlines
every referenced `NEXT_PUBLIC_*` value at build time. In the before build, the canary appeared in:

- `.next/static/chunks/app/(factory)/factory/runs/new/page-ebd0eb39e705d721.js` (public JS)
- `.next/static/chunks/app/(factory)/factory/runs/[runId]/page-088a215953c1faee.js` (public JS)
- `.next/server/app/factory/runs/new.html`: the statically prerendered page, which rendered it into
  the token field as `value="REA_CANARY_TOKEN_7f3c9e2a"`. Anyone who loads `/factory/runs/new` and
  views the page source gets the token, with no JS needed.

So any real token put in that variable would be public, and it is the token that starts and cancels
pipeline runs. The design was unsafe whether or not a value was set: the documented configuration
path led straight to disclosure.

**Fix.**
- Writes now go to same-origin Next route handlers: `src/app/api/factory/runs/route.ts` and
  `src/app/api/factory/runs/[runId]/cancel/route.ts`, through `src/lib/factory/factory-write-proxy.ts`.
  These add `Authorization: Bearer` from the server-only `FACTORY_API_TOKEN`, read at request time.
- The proxy rejects a cross-site `Origin` (403), because it attaches a credential the caller does not
  hold, which is a CSRF risk. It caps bodies at 16 KiB and accepts only `run_<32 hex>` ids on cancel,
  so a crafted id cannot change the upstream path. It maps an unreachable service to
  `502 SERVICE_UNREACHABLE`, which the client shows as "offline".
- `NEXT_PUBLIC_FACTORY_API_TOKEN`, the token field, the sessionStorage hook (`useFactoryToken.ts`) and
  every client `Authorization` header are removed. With the token on the server, the browser has
  nothing to hold. `.env.example` documents `FACTORY_API_TOKEN` and `FACTORY_API_URL` as server-only.
- Reads (tasks, runs, SSE, archive) still go directly to the API, which does not require a token for
  reads.

**After.** Neither canary appears anywhere under `.next` (static, server, standalone; webpack cache
excluded). The server canary is not in the build at all, because it is read at runtime. The
prerendered `new.html` no longer has a token field. `/api/factory/runs` and
`/api/factory/runs/[runId]/cancel` show as dynamic (`ƒ`) routes of 142 B. Unit tests:
`tests/lib/factory/factory-write-proxy.test.ts` (7 tests).

### F2: open write endpoints and wildcard bind (High, observed live; fix partly operational)

On the running service (`pipelineMode: "real"`):

- `POST /api/v1/runs` with no `Authorization` header and `{}` returned **422 VALIDATION_FAILED**, not
  401. The request passed authentication and reached body validation.
- `POST /api/v1/runs/run_000…000/cancel` with no header returned **404 RUN_NOT_FOUND**, not 401.

So the instance runs without `FACTORY_API_TOKEN`. That mode is designed to be open, and the service
logs a startup warning. `ServiceSettings.host` defaulted to `0.0.0.0`, so by default anyone who could
reach port 8000 on the network could queue real pipeline runs (Docker plus subprocesses) or cancel
them. When the token *is* set, enforcement works: it is compared in constant time, and the existing
tests `test_create_run_requires_bearer_token` and `test_cancel_queued_run_and_cancel_requires_auth`
pass.

**Fix.** The default bind is now `127.0.0.1` (`settings.py`, service README). Remote exposure now
requires an explicit `FACTORY_HOST=0.0.0.0`, and the README says to set it only with a token. Test:
`test_service_binds_loopback_by_default`. Setting the token itself is configuration, not code.

### F3: headers and banners (Low, observed)

- **Before.** Dashboard responses carried `X-Powered-By: Next.js` and no `X-Content-Type-Options`,
  `X-Frame-Options`/`frame-ancestors`, `Referrer-Policy` or `Permissions-Policy`. API responses
  carried `server: uvicorn` and none of those headers.
- **Fix (frontend, `next.config.ts`).** `poweredByHeader: false`, plus on all routes:
  `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: strict-origin-when-cross-origin`, a restrictive `Permissions-Policy`, and
  `Content-Security-Policy: frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'`.
  The CSP leaves out `script-src` and `connect-src` on purpose. Next's inline bootstrap needs nonces
  for a strict `script-src`, and the API origin is configurable.
- **Fix (API).** `security_headers_middleware.py` adds `nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy: no-referrer` and `frame-ancestors 'none'` to every response, including `/docs`.
  `/docs` still works because its CDN assets are not restricted. `__main__.py` passes
  `server_header=False` to uvicorn. Tests: `test_responses_carry_security_headers` and
  `test_server_runs_without_banner_or_proxy_headers`.
- **After (observed on the dev server, port 3001).** All five headers are present and `X-Powered-By` is
  gone. The running API process was not restarted, so its live headers change on the next restart.
  The new behaviour is covered by the tests above.

### F4: source maps (Info, observed)

No `.map` files were found in either build. `productionBrowserSourceMaps` was already `false`. It is
now set explicitly in `next.config.ts` so that a later change has to be deliberate. For how REA's
`unknown` status was interpreted, see section 3.

### F5: URLs and paths in output (Info, observed)

- The only non-library URL in client JS is `http://localhost:8000` (4 occurrences). It is the default
  API base, used because `.env.local` does not set `NEXT_PUBLIC_FACTORY_API_URL`. No internal hostnames
  were found.
- REA's route inventory lists only public page routes (`/factory`, `/factory/runs`, `/factory/runs/`,
  `/factory/runs/new`, `/factory/tasks`, `/harbor`), and these match the app.
- Server bundles (`.next/server/app/**/page.js`) contain absolute build paths such as
  `D:\…\src\components\…` in Next's client-reference error strings. That is standard Next output, and
  it is server-side only. It does not appear in `.next/static`.

### F6: leftover JobMesh code (Info, observed)

There were no matches for `jobmesh`, `posthog`, `logo.dev` or `GOOGLE_CLIENT` in `.next/static` or
`.next/server`. The local, git-ignored `apps/frontend/.env.local` still defines JobMesh-era
`NEXT_PUBLIC_*` keys: Google OAuth client id, a logo.dev token, a PostHog key, and API/subdomain URLs.
Next inlines only variables the code references, and none are referenced, so none reached the bundle.
That file was not edited. In tracked code, one service test fixture still named tasks `jobmesh/<slug>`.
It now uses `task-factory/<slug>`, matching the real tasks.

### F7: bundle weight (Info, observed)

Shared first-load JS is 102 kB. Routes range from 103 kB (API handlers, `/`) to 115 kB
(`/factory/runs/[runId]`). The largest raw chunks are React/Next framework code (190, 174, 173, 122
and 113 kB before gzip), and every app route chunk is 16 kB or smaller. `.next/static` totals
1.77 MB, the same before and after. REA parsed every file: 33 before and 35 after, with 0 parse
failures. Semantic coverage is `partial` because two framework chunks hit REA's alias-state budget.
That limits REA's data-flow facts for React internals, not the file inventory.

### F8: API surface (Info, observed)

- **Errors.** 404, 405 (TRACE), malformed JSON, invalid cursors, path-traversal attempts
  (`..%2F` in slug and file kind) and validation failures all return the `{data, meta, error}`
  envelope with a request id. None of them contains a stack trace, absolute path or exception type.
  Unhandled exceptions return a generic `INTERNAL_ERROR` and log the trace server-side.
- **CORS.** Only the configured dashboard origin is allowed. A preflight from `https://evil.example`
  gets 400 with no `Access-Control-Allow-Origin`, and `allow_credentials` is `false`.
- **`/docs` and `/openapi.json`.** These are public and list every route. The spec declares no
  security scheme, so the token requirement appears only as a documented 401 response. This is a
  deliberate developer convenience, and the API is meant to be documented.

## 5. Verification

| Check | Before | After |
|---|---|---|
| `npx tsc --noEmit` | clean | clean |
| `npx eslint .` | clean | clean |
| `npx vitest run` | 26 passed | 33 passed (+7 proxy tests) |
| `pytest tests/service -q` | 46 passed | 49 passed (+3: headers, loopback default, no banner) |
| Canary in `.next` (excl. cache) | 8 files (2 public chunks, prerendered HTML, server pages, standalone copies) | 0 |
| `/factory`, `/factory/runs/new`, `/factory/runs`, `/factory/tasks`, `/harbor` on :3001 | 200 | 200 |
| `POST /api/factory/runs/run_000…/cancel` via the proxy | n/a | 404 `RUN_NOT_FOUND` from the service (proxy round-trip works) |
| Proxy with `Origin: https://evil.example` | n/a | 403 `FORBIDDEN`, service not called |

## 6. Residual risks

1. **The dashboard is now the write gate.** Anyone who can reach the Next server can start or cancel
   runs through `/api/factory/*`. That is no worse than before, when the token was public, but the
   dashboard needs its own access control (SSO or auth at the reverse proxy, or a private network)
   before it is exposed. Cross-site abuse is blocked by the Origin check.
2. **One rate-limit bucket.** Every proxied write arrives from the Next server's address, so the
   per-IP limiter (burst 5, 12/min) is shared by all dashboard users. Trusting `X-Forwarded-For` was
   left off on purpose because it is spoofable without a trusted proxy.
3. **The running API instance has no token** and still uses the old headers until it is restarted.
   Set `FACTORY_API_TOKEN` in both the service and the dashboard server environment before any
   non-local use.
4. **No strict CSP `script-src`/`connect-src`** (needs nonce plumbing) and **no HSTS**. HSTS belongs
   at the TLS-terminating proxy.
5. **Swagger UI loads `swagger-ui-dist@5` from jsDelivr** (FastAPI default, floating major version).
   For production, disable `/docs` or self-host the assets.
6. **`NEXT_PUBLIC_FACTORY_API_URL` defaults to `http://localhost:8000`.** Production builds must set
   it, or the browser will try localhost.
7. **REA coverage limits.** Credential-marker rules do not cover unprefixed bearer strings. Some large
   members in `.next/server` exceeded the text allowance (`unknown`). Semantic analysis of two
   framework chunks is partial. None of REA's results proves the application is secure.
