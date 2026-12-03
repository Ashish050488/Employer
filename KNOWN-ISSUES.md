# Known issues

Everything currently broken or failing in this repo, as of 2 Dec 2026.

All of these failures also happen in the original JobMesh repo. None of them came
from removing the job-seeker side. A "likely cause" is read off the error message,
not confirmed by debugging.

## Summary

| Area | Status |
| --- | --- |
| Backend tests | 30 failing (about 1,207 passing) |
| Frontend tests | 64 failing tests across 14 files |
| Frontend typecheck | Passes |
| Frontend lint | Passes (0 errors, 14 warnings) |
| Frontend build | Compiles; last step fails on Windows (see below) |
| App boot | Backend and frontend both start cleanly |

Run them with:

```bash
cd apps/backend  && pnpm test       # node --test
cd apps/frontend && npx vitest run
```

---

## Backend

### 1. Apply tests need MongoDB transactions (largest group)

- **Files:** `tests/api/public-apply-assignment-routes.test.js`, `tests/api/employer-applicants-assignment-list.test.js`
- **Error:** `Transactions require a replica set. Local standalone mongod does not support them.`
- **Cause:** submitting an application uses a MongoDB transaction. The local
  MongoDB runs standalone, and transactions only work on a replica set.
- **Not a code bug:** production (Atlas) is a replica set.
- **Fix:** run local MongoDB as a single-node replica set. Add
  `replication: { replSetName: rs0 }` to `mongod.cfg`, restart it, then run
  `rs.initiate()` once in `mongosh`.
- **Also affects the running app:** a candidate cannot submit an application
  against this local database until this is done.

### 2. Company settings tests: duplicate key

- **File:** `tests/api/employer-company-routes.test.js`
- **Failing tests:**
  - GET returns 404 NO_COMPANY before onboarding
  - PATCH rejects a forged companyId
  - gating — company update: 403 as Member, 200 as Founder
- **Error:** `E11000 duplicate key error ... company_members_companyId_employerUserId`
- **Likely cause:** the test inserts a `company_members` row that onboarding
  has already created, so the second insert collides with the unique index.
  The test setup is out of date with the onboarding code.

### 3. Careers page returns more fields than the test expects

- **File:** `tests/api/public-apply-assignment-exposure.test.js`
- **Failing test:** "a company with no assignment-bearing postings keeps every pre-chunk field"
- **Got:** `postedAt` and `workplaceType`, which the test does not list.
- **Likely cause:** those fields were added to the public posting list later, and
  the test was never updated. Check that exposing them publicly is intended,
  then update the test.

### 4. AI boot-log and scraper-pool tests describe old behaviour

- **Files:** `tests/gemma/gemma-runtime.test.js`, `tests/gemma/env-flags.test.js`
- **Boot log:** the tests expect a single `[gemma] Initialized — scoring pool: …`
  line. The code now prints one `[ai] <tier> tier: …` line per tier (employer,
  seeker, scraper).
- **Scraper pool:** the tests expect the scraper AI client to be `null`, or to
  share the scoring client, in setups where the code now builds its own.
- **`SCRAPER_JD_EXTRACTION_ENABLED=false skips scraped JD parsing`:** fails with
  `Gemma is not configured`.
- **Cause:** the AI runtime was rewritten to use per-tier model lists, and these
  tests were not updated.
- **Cleanup note:** in this employer-only repo the "seeker" and "scraper" AI
  tiers have no callers left. They could be removed along with these tests.

### 5. Calendar invite is missing the meeting link

- **File:** `tests/services/interview-notification-service.test.js`
- **Failing test:** "confirmation sends exactly one .ics per recipient"
- **Error:** `meeting url must be in DESCRIPTION`
- **Possible real bug:** the `.ics` attachment sent on interview confirmation
  may not include the video-call link in its description. Candidates would then
  not see the link in their calendar. Worth checking by hand.

### 6. AI usage alert prints numbers in Indian format

- **File:** `tests/api/admin-email-alerts.test.js`
- **Failing test:** "crossing the token threshold sends exactly one alert"
- **What happens:** the email says `20,00,000` (Indian grouping). The test
  expects `2,000,000`.
- **Cause:** number formatting uses the `en-IN` locale. Decide which format
  you want and change either the code or the test.

### 7. Route-order test reads the wrong file

- **File:** `tests/api/assignment-mount-order.test.js`
- **Failing test:** "src/server.js mounts both assignment routers ABOVE the apply catch-all"
- **Cause:** routes moved from `server.js` into `src/register-routes.js`, but
  the test still reads `server.js` as text. The route order itself is correct.
- **Fix:** point the test at `register-routes.js`.

---

## Frontend

### 8. Tests that use localStorage crash (most frontend failures)

- **Files:** `tests/components/apply/ApplyFormClient.assignment.test.tsx` (25 tests), `tests/components/apply/assignment-draft.test.ts` (13 tests)
- **Error:** `TypeError: Cannot read properties of undefined (reading 'clear')`
- **Likely cause:** test environment, not app code. The tests call
  `localStorage.clear()`, and under the installed Node (v26) `localStorage` is
  `undefined` in the test environment.
- **Fix:** run the tests on Node 20/22 LTS, or stub `localStorage` in
  `tests/setup.ts`.

### 9. Tests looking for buttons or text that changed

The UI was redesigned and these tests still look for the old labels or structure.

| File | What the test looks for | Error |
| --- | --- | --- |
| `employer/assignments/AssignmentsPage.test.tsx` | Archive / Unarchive / Clone / View buttons | Not found (row actions likely moved into a menu) |
| `employer/review/assignment-analytics-wiring.test.tsx` | Edit button | Not found (same cause) |
| `employer/jobs/gating-posting.test.tsx` | "Close posting" text | Not found |
| `employer/jobs/pool-reschedule.test.tsx` | "This interview's time has passed." and the close-posting warning | Not found |
| `employer/jobs/ScheduleInterviewModal.test.tsx` | Label "Phone number to call" | Not found |
| `apply/ApplyPageLayout.test.tsx` | Fixed tab order of the apply form fields | Order changed |
| `employer/jobs/pipeline-redesign.test.tsx` | Stage colour `#1D9E75` | Now a CSS variable `var(--cat-green)` |
| `pages/employer/settings/team/settings-sidebar.test.tsx` | 6 settings links | There are 7 |

### 10. Tests broken by their own setup

| File | Error | Cause |
| --- | --- | --- |
| `employer/NewPosting.analytics.test.tsx` | `No "PageShell" export is defined on the "@/components/ui" mock` | The test mocks `@/components/ui` but the page now uses `PageShell` from it |
| `employer/jobs/gating-ranked.test.tsx` | `invariant expected app router to be mounted` | The component now uses the Next.js router; the test does not provide one |
| `employer/jobs/gating-review.test.tsx`, `employer/jobs/gating-notes.test.tsx` | `Cannot read properties of null (reading 'postingId')` | The component reads a value the test never provides |

---

## Build and tooling

### 11. `next build` fails at the last step on Windows

- **Error:** `EPERM: operation not permitted, symlink …` while copying the
  standalone output.
- **Cause:** `output: 'standalone'` creates symlinks, and Windows blocks that
  without Developer Mode or admin rights. Compiling, type-checking and page
  generation all succeed.
- **Fix:** build on the Linux server as before, or enable Windows Developer Mode.

### 12. Lint warnings (14, no errors)

- Unused variables:
  - `src/components/apply/useApplyScreening.ts`
  - `tests/api/employer-team-api.test.ts`
  - `tests/components/employer/jobs/PostingForm.assignment.test.tsx`
- `<img>` instead of `next/image`:
  - `src/components/company/CompanyLogoMark.tsx`
  - `src/components/ui/Avatar.tsx`
- Unused expression: `src/components/employer/jobs/PostingOverview.tsx:90`
- Anonymous default export: `src/theme/brand.ts`

---

## Content

### 13. Legal text still describes a job board

`src/components/legal/Legal.tsx` and `src/components/legal/PrivacySections.ts`
describe JobMesh as a job aggregator and talk about seeker accounts. This needs
rewriting for a hiring product. That is a legal decision, so it was not changed.

### 14. Leftover "seeker" names

- Some code comments still mention the seeker app. They are harmless.
- Some database field names keep the word, such as `seekerNotesMarkdown`
  on assignment submissions. These match stored data, so renaming them needs a
  data migration.
