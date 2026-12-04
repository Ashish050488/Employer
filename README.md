<div align="center">

# JobMesh Hire & Harbor Task Pipeline

**Full-stack Employer ATS, Candidate Application Portal, Demo Prototype Workspace, and Track 1 Harbor Task Generation Pipeline**

[![Next.js](https://img.shields.io/badge/Frontend-Next.js%2015%20%2B%20React%2019-000000?style=flat-square&logo=nextdotjs)](apps/frontend/package.json)
[![Express](https://img.shields.io/badge/Backend-Express%205%20%2B%20MongoDB-111827?style=flat-square&logo=express)](apps/backend/package.json)
[![Monorepo](https://img.shields.io/badge/Monorepo-pnpm%20%2B%20Turborepo-2563EB?style=flat-square)](package.json)
[![Harbor](https://img.shields.io/badge/Track%201-Harbor%200.25.x%20%28pallets%2Fclick%29-059669?style=flat-square)](apps/harbor-pipeline/README.md)

[Architecture](#-system-architecture) • [Hiring Lifecycle](#-end-to-end-hiring--dpdp-flow) • [Features](#-core-platform--ats-features) • [Demo Mode](#-demo-prototype-mode-no-oauth--no-db) • [Harbor Pipeline](#-harbor-track-1-pipeline-appsharbor-pipeline) • [Quick Start](#-quick-start)

</div>

---

## Overview

This repository hosts two cohesive systems inside a single **pnpm + Turborepo** monorepo:

1. **JobMesh Hire Platform (`apps/frontend`, `apps/backend`, `packages/shared`, `apps/nginx`)**
   - Multi-surface **Employer ATS**, **Candidate Application Portal**, **Admin Console**, and **DPDP Compliance** platform built on Next.js 15 (`:3001`) and Express 5 + MongoDB (`:3000`).
   - Includes a zero-setup **Demo Prototype Mode** allowing anyone to click **Enter** on `/employer/login` and explore pipelines, bulk actions, availability rules, referral analytics, and candidate withdrawal without configuring Google OAuth or MongoDB.
2. **Harbor Track 1 Coding Task Pipeline (`apps/harbor-pipeline`)**
   - Standalone Python pipeline targeting `pallets/click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) to synthesize diverse coding tasks, generate reference patches + `pytest` suites, and run repeatable Dockerized Harbor `nop` (`0.0`) vs. `oracle` (`1.0`) validation.

---

## System Architecture

```mermaid
flowchart LR
    Client["Browser Client"] --> Nginx["Nginx Subdomain Router"]

    subgraph Subdomains["Audience Subdomain Routing"]
        Nginx -->|"hire.jobmesh.in"| FE
        Nginx -->|"apply.jobmesh.in"| FE
        Nginx -->|"admin.jobmesh.in"| FE
        Nginx -->|"jobmesh.in & health"| FE
        Nginx -->|"api.jobmesh.in"| BE
    end

    subgraph Frontend["apps/frontend - Next.js 15 on :3001"]
        FE["Middleware Host Rewriter"]
        FE --> EmpUI["Employer ATS (/employer)"]
        FE --> ApplyUI["Careers, Apply & Self-Service (/apply/status)"]
        FE --> AdminUI["Internal Admin (/admin)"]
        EmpUI -->|"jm_demo_employer=1"| DemoProxy["Next API + Client Demo Store"]
    end

    subgraph Backend["apps/backend - Express 5 on :3000"]
        BE["register-routes.js"]
        BE --> RHealth["/api/health & /api/health/detailed"]
        BE --> REmp["/api/employer/*"]
        BE --> RPub["/api/public/*"]
        BE --> RAdmin["/api/admin/*"]
        BE --> RDPDP["/api/dpdp/*"]
        BE --> Workers["Background Cron Workers (AI Scoring, Reminders, Budget Alerts)"]
    end

    REmp --> DB[("MongoDB Replica Set")]
    RPub --> DB
    RAdmin --> DB
    RDPDP --> DB
    Workers --> DB
    RPub --> Email["Resend + .ics Calendar Generator"]
    REmp --> Email
    EmpUI -.->|"Live Backend Mode"| BE
    ApplyUI --> RPub
```

---

## Workspace Structure

```text
Employer-master/
├── package.json                      # Root Turborepo scripts (dev, build, test, lint, typecheck)
├── pnpm-workspace.yaml               # Workspace definition (apps/*, packages/*)
├── turbo.json                        # Pipeline task graph
├── KNOWN-ISSUES.md                   # Documented pre-existing test/environment notes
├── NAMING-CONVENTIONS.md             # Codebase naming, module split, and boundary rules
│
├── apps/
│   ├── frontend/                     # Next.js 15 + React 19 + Tailwind CSS + Vitest (:3001)
│   │   ├── src/app/(employer)/       # ATS dashboard, jobs, kanban/bulk actions, team, settings
│   │   ├── src/app/(apply)/          # Public careers, apply flow, /apply/status self-service
│   │   ├── src/app/(admin)/          # Admin portal
│   │   ├── src/app/(site)/           # Marketing / site pages
│   │   ├── src/app/api/employer/     # Demo cookie (/auth/demo) & SSR proxy handler
│   │   ├── src/lib/demo/             # In-memory Demo Prototype Mode store & fetch shim
│   │   └── tests/                    # Vitest suites (including tests/demo-auth.test.ts)
│   │
│   ├── backend/                      # Express 5 ESM API + MongoDB + node --test (:3000)
│   │   ├── src/api/employer/         # Postings, applicants, bulk actions, availability, referrals
│   │   ├── src/api/public/           # Apply, referral tracking, booking, status & withdrawal
│   │   ├── src/api/admin/            # Feature flags, audit logs, AI usage, email logs
│   │   ├── src/api/dpdp/             # Consent, anonymization, export, retention
│   │   ├── src/services/             # Screening rules, scheduling constraints, .ics, emails
│   │   └── tests/                    # node:test + supertest unit and integration suites
│   │
│   ├── nginx/                        # Production reverse-proxy vhosts (jobmesh.conf)
│   │
│   └── harbor-pipeline/              # Track 1 Harbor 0.25.x benchmark task pipeline
│       ├── src/harbor_pipeline/      # Analyzer, blueprint/LLM generator, Docker/worktree verifier
│       ├── tasks/                    # 3 generated click benchmark tasks
│       └── evidence/                 # evidence.json & evidence.md repeatability reports
│
└── packages/
    └── shared/                       # @jobmesh/shared TypeScript workspace package
```

---

## End-to-End Hiring & DPDP Flow

```mermaid
sequenceDiagram
    actor Candidate
    participant ApplyUI as "Public Apply & Status UI"
    participant API as "Express Backend"
    participant Rules as "Screening & Referral Services"
    participant DB as "MongoDB + Audit Log"
    participant ICS as "Email & .ics Generator"

    Candidate->>ApplyUI: Open job link (?ref=token) & submit application
    ApplyUI->>API: POST /api/public/apply/:slug/:postingId
    API->>Rules: Validate referral expiry/maxUses & evaluate screeningRules
    Rules-->>API: Auto-shortlist stage + auto-tags (passed vs knockout)
    API->>DB: Save application, consent, referral attribution, stage history
    API-->>ApplyUI: Return confirmation + signed statusToken (/apply/status?token=...)

    Note over Candidate,ICS: Interview Scheduling & Calendar Invite
    Candidate->>API: Book proposed or pool slot (/api/public/interviews/...)
    API->>Rules: Enforce minNoticeHours, bufferMinutes, maxBookingsPerDay
    API->>ICS: Build confirmation email + .ics attachment
    ICS-->>Candidate: Send .ics with "Join the call: <meetingUrl>" in DESCRIPTION

    Note over Candidate,DB: Candidate Self-Service Withdrawal
    Candidate->>ApplyUI: Visit /apply/status?token=...
    ApplyUI->>API: GET /api/public/applications/status
    Candidate->>ApplyUI: Click "Withdraw application & revoke consent"
    ApplyUI->>API: POST /api/public/applications/withdraw
    API->>DB: Mark withdrawn, set futureOpportunitiesConsent=false, append audit log
```

---

## Core Platform & ATS Features

| Feature Area | Backend Modules & Routes | Frontend / Demo Support | Key Capabilities |
| --- | --- | --- | --- |
| **Screening Auto-Shortlist & Tagging** | `screening-rules-service.js`, `employer-postings-routes.js`, `apply-service.js`, `apply-projections.js` | `Posting.screeningRules` (`employer-jobs.ts`), Demo store | Configurable `minYearsExperience`, `autoShortlistOnPass`, `autoTagOnPass`, and `autoTagOnKnockout`; `screeningRules` stripped from public job responses. |
| **Scheduling Buffers, Notice & Daily Caps** | `scheduling-constraints-service.js`, `availability-helpers.js`, `employer-availability-routes.js`, `interview-pool-booking-service.js` | `GET/PUT /employer/me/availability`, `GET /employer/me/availability/suggestions` | Validates `minNoticeHours`, `bufferMinutes`, and `maxBookingsPerDay` on slot suggestions and public bookings (`SLOT_TOO_SOON`, `SLOT_CONFLICTS_WITH_BUFFER`, `DAILY_CAP_REACHED`); pool booking recycles rejected slots. |
| **Calendar `.ics` Meeting Links** | `interview-notification-helpers.js` | Demo & live interviews | Ensures video interview `.ics` calendar attachments embed `Join the call: <meetingUrl>` inside `DESCRIPTION`. |
| **Referral Campaign Caps & Metrics** | `referral-validators.js`, `referral-link-model.js`, `employer-referral-routes.js`, `referral-attribution-service.js` | `employer-referrals-api.ts`, Demo store | Supports `expiresAt` deadlines, `maxUses` caps, `PATCH /referral-links/:linkId`, and computed `conversionRate`, `remainingUses`, `isExpired`, and `isCapped`. |
| **Bulk Pipeline Actions & Audit Feed** | `employer-applicant-routes.js`, `bulk-stage-move-service.js`, `applicant-archive-service.js` | `POST /employer/applicants/bulk-move`, `POST /employer/applicants/bulk/archive` | Move or archive multiple applicants in one operation with reason codes, stage history updates, and activity feed entries. |
| **Candidate Self-Service & DPDP Withdrawal** | `application-status-service.js`, `public-apply-routes.js` (`GET /applications/status`, `POST /applications/withdraw`) | `/apply/status` (`ApplicationStatusClient.tsx`) | Signed HMAC status tokens (`30d` TTL), candidate-safe status projection, one-click withdrawal revoking `futureOpportunitiesConsent`, and immutable audit logging. |

---

## Demo Prototype Mode (No OAuth / No DB)

Demo Mode lets evaluators explore the full Employer ATS UI without setting up Google OAuth credentials or a MongoDB cluster:

```mermaid
flowchart TD
    Login["/employer/login"] -->|"Click 'Enter'"| DemoAuth["POST /api/employer/auth/demo"]
    DemoAuth -->|"Sets cookie jm_demo_employer=1"| Guard{"Demo Cookie Present?"}
    Guard -->|"Yes (Client)"| FetchShim["client-demo-fetch.ts"]
    Guard -->|"Yes (SSR)"| ServerFetch["server-fetch.ts"]
    FetchShim --> Store["employer-demo-store.ts"]
    ServerFetch --> Store
    Guard -->|"No"| RealAPI["Express Backend (:3000)"]
```

- **Employer Prototype Access**: Open `http://localhost:3001/employer/login` and click **Enter** (issues `jm_demo_employer=1` and signs in as `Aarav Mehta (Demo)` at `Acme Labs (Demo)`).
- **Candidate Withdrawal Preview**: Open `http://localhost:3001/apply/status?token=demo` or click **Load demo application** on `/apply/status` to test status inspection and DPDP consent revocation.
- **Included Demo Mutations**: Creating jobs with `screeningRules`, updating scheduling constraints, querying slot suggestions, managing referral campaign caps/metrics, bulk-moving stages, bulk-archiving candidates, and seeing live updates in the company activity feed.

---

## Harbor Track 1 Pipeline (`apps/harbor-pipeline`)

An isolated Python pipeline generating verifiable Harbor `0.25.x` benchmark tasks from `pallets/click` (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`):

```mermaid
flowchart LR
    Init["init-base: Clone pinned pallets/click commit"] --> Analyze["Analyzer & Diversity: Inspect AST and avoid duplicates"]
    Analyze --> Gen["generate --mode auto: Emit instruction, solution, tests patches"]
    Gen --> Gate["Fail-to-Pass Gate: tests.patch fails on base, passes with solution"]
    Gate --> Eval["validate --repeat 2: Harbor Docker nop vs oracle runs"]
    Eval --> Report["Evidence Output: evidence.json and evidence.md"]
```

### Verified Evidence Summary ([evidence.md](apps/harbor-pipeline/evidence/evidence.md))

| Task Package | Category | Harbor Lint | `nop` Rewards (2 runs) | `oracle` Rewards (2 runs) |
| --- | --- | --- | --- | --- |
| `click-duration-param-type` | `types` | PASS | `0.0, 0.0` | `1.0, 1.0` |
| `click-group-command-aliases` | `routing` | PASS | `0.0, 0.0` | `1.0, 1.0` |
| `click-mutually-exclusive-options` | `parsing` | PASS | `0.0, 0.0` | `1.0, 1.0` |

---

## Quick Start

### 1. Install Dependencies

```bash
pnpm install
```

### 2. Run Frontend Only (Demo Prototype Mode — Instant Preview)

```bash
cd apps/frontend
cp .env.example .env.local
pnpm dev
```

Then visit:
- Employer ATS Login: `http://localhost:3001/employer/login` (click **Enter**)
- Candidate Self-Service Status / Withdrawal: `http://localhost:3001/apply/status?token=demo`

### 3. Run Full Stack (Frontend + Backend + MongoDB)

Configure `apps/backend/.env` (from `apps/backend/.env.example`) with a reachable **MongoDB Replica Set** (`MONGO_URI`), `JWT_SECRET`, and optional AI/Resend keys, then from the repository root:

```bash
pnpm dev
```

- **Backend API**: `http://localhost:3000` (`/api/health`)
- **Frontend App**: `http://localhost:3001`

### 4. Run Harbor Track 1 Pipeline

```powershell
cd apps/harbor-pipeline
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt

# Clone/verify pinned pallets/click commit, generate 3 tasks, and validate twice
.\.venv\Scripts\python -m harbor_pipeline init-base
.\.venv\Scripts\python -m harbor_pipeline generate --count 3 --mode auto
.\.venv\Scripts\python -m harbor_pipeline validate --repeat 2
```

---

## Testing & Verification

### Backend Unit Tests (`apps/backend`)

```bash
cd apps/backend
node --test \
  tests/services/interview-notification-service.test.js \
  tests/services/interview-type-emails.test.js \
  tests/services/screening-rules-service.test.js \
  tests/services/scheduling-constraints.test.js \
  tests/services/referral-campaign.test.js \
  tests/services/application-status-service.test.js
```

> **Note:** Full `pnpm --filter backend test` includes integration tests requiring a live MongoDB replica set (`MONGO_URI`). See [KNOWN-ISSUES.md](KNOWN-ISSUES.md) for local replica-set setup notes.

### Frontend Checks (`apps/frontend`)

```bash
cd apps/frontend
pnpm typecheck
pnpm lint
npx vitest run tests/demo-auth.test.ts
```

---

## Subdomain Production Routing (`apps/nginx`)

In production, one Next.js process (`:3001`) and one Express process (`:3000`) sit behind [apps/nginx/jobmesh.conf](apps/nginx/jobmesh.conf):

| Subdomain | Upstream | Audience Served |
| --- | --- | --- |
| `jobmesh.in` | Next.js `:3001` | Public landing & site pages (`(site)`) |
| `hire.jobmesh.in` | Next.js `:3001` | Employer ATS (`(employer)`) |
| `apply.jobmesh.in` | Next.js `:3001` | Careers, application flow & `/apply/status` (`(apply)`) |
| `admin.jobmesh.in` | Next.js `:3001` | Internal admin portal (`(admin)`) |
| `health.jobmesh.in` | Next.js `:3001` | Health & status checks |
| `api.jobmesh.in` | Express `:3000` | Backend REST API & webhooks |

---

## Additional Documentation

- [NAMING-CONVENTIONS.md](NAMING-CONVENTIONS.md) — Architectural conventions, file sizing, and employer/apply/admin isolation rules
- [KNOWN-ISSUES.md](KNOWN-ISSUES.md) — Baseline repository test behavior and Windows/MongoDB environment caveats
- [apps/backend/README.md](apps/backend/README.md) — Backend API mounts and worker overview
- [apps/nginx/README.md](apps/nginx/README.md) — Subdomain Nginx + Let's Encrypt DNS-01 wildcard setup
- [apps/harbor-pipeline/README.md](apps/harbor-pipeline/README.md) — Harbor Track 1 CLI commands & Docker execution
