# JobMesh Hire — API

Express + MongoDB backend for the employer side of JobMesh: an applicant
tracking system with AI-ranked applicants.

## What it serves

| Area | Mount | Notes |
| --- | --- | --- |
| Employer app | `/api/employer/*` | Auth, company, postings, applicants, pipeline stages, assignments, interviews, team, tags, import/export |
| Candidate pages | `/api/public/*` | Careers pages, apply form, interview booking, assignment uploads, DPDP data export |
| Admin | `/api/admin/*` | Admin auth and team, employer access approval, feature flags, audit log, email log, AI usage and alerts, DPDP queue |
| Health | `/api/health` | Unauthenticated liveness; `/api/health/detailed` is admin-only |

Background work runs in-process: the applicant scoring queue, 24h interview
reminders, assignment-file reconciliation and the AI budget alert check.

## Run

```bash
cp .env.example .env   # then fill in the REQUIRED values
pnpm dev               # nodemon on src/server.js
pnpm test              # node --test
```

Needs a reachable MongoDB (`MONGO_URI`). AI keys are optional: without them the
server boots and applicants simply are not scored.

## Conventions

See `NAMING-CONVENTIONS.md` at the repo root.
