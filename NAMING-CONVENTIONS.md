# Task Factory — Naming Conventions

**Stack:** Python 3.12 (`apps/harbor-pipeline`: pipeline CLI + FastAPI service) · Next.js 15 + React 19 + TypeScript + Tailwind v4 (`apps/frontend`).

**What this document covers:** Naming rules for files, folders, variables, functions, types, components, hooks, API routes, JSON keys, environment variables, and git branches and commits.

---

## The single most important rule

> **A name must be fully readable. No shortcuts, no abbreviations, no guessing.**

If a new engineer has to pause and think "what does this short word mean?", the name has failed. Spell things out. A longer name that reads cleanly is always better than a short name that's clever.

This means:

- ✅ `validationReport` ❌ `valRpt` ❌ `report`
- ✅ `taskSlug` ❌ `ts` ❌ `slug` (when more than one slug is in scope)
- ✅ `index` ❌ `idx` ❌ `i`
- ✅ `configuration` ❌ `cfg`
- ✅ `pendingRuns` ❌ `pendRuns` ❌ `pr`

**The only short forms allowed** are recognized acronyms and standard identifiers:

- `id` (identifier)
- `url` (uniform resource locator)
- `api` (application programming interface)
- `pdf`, `csv`, `json`, `toml` (file format names)
- `sse` (Server-Sent Events)
- `llm`, `ai` (always lowercase in identifiers)

Anything outside this list: spell it out.

---

## 1. Universal casing rules

| What | Casing | Example |
|---|---|---|
| Variables and functions (JS/TS) | `camelCase` | `pendingRuns`, `fetchTaskDetail` |
| TypeScript types, interfaces, classes, React components | `PascalCase` | `FactoryRun`, `TaskCatalog` |
| Python modules, functions, variables | `snake_case` | `task_generator.py`, `validate_task()` |
| Python classes | `PascalCase` | `TaskBlueprint`, `PackagedTask` |
| Truly fixed constants | `UPPER_SNAKE_CASE` | `DEFAULT_FACTORY_API_URL` |
| API URL paths | `kebab-case` lowercase | `/api/v1/runs/{runId}/cancel` |
| JSON keys in API requests/responses | `camelCase` | `{ "taskSlug": "click-duration-param-type", "isFinished": true }` |
| Environment variables | `UPPER_SNAKE_CASE` | `FACTORY_API_TOKEN`, `NEXT_PUBLIC_FACTORY_API_URL` |
| Git branches | `type/kebab-case` | `feat/run-console` |
| CSS classes | `kebab-case` | `fx-button`, `harbor-page` |

Keep each layer in its native style: Python stays `snake_case` internally and the API layer maps to `camelCase` JSON.

---

## 2. File length — hard limit

> **No source file shall exceed 200 lines of code.**

Counting rules:
- Imports, exports, type definitions, blank lines, and comments all count toward the 200-line limit.
- 200 lines is the **hard ceiling**, not a target. Most files should be 50–150 lines.
- The only exception is auto-generated or configuration files (e.g., `package.json`, `tsconfig.json`, `pyproject.toml`, generated task packages).

When a file approaches 180 lines, it must be split. Common splits:

| Source file getting too long | How to split |
|---|---|
| Route module with many handlers | One module per resource; the router only wires URL → handler. |
| React page with several sub-sections | Extract each section into its own component file. |
| Module with multiple distinct operations | Split by operation. |
| Type file declaring many unrelated types | Group related types into separate files. |

A file that does one thing in 50 lines is always better than a file that does ten things in 500 lines.

---

## 3. File naming

### 3.1 Python files

`snake_case.py`, named for what the module does: `task_generator.py`, `repo_manager.py`, `request_guards.py`. Tests are `test_<module>.py`.

### 3.2 React component files

Component files use `PascalCase.tsx`. The file name matches the exported component name exactly.

| Component | File name |
|---|---|
| `FactoryShell` | `FactoryShell.tsx` |
| `TaskCatalog` | `TaskCatalog.tsx` |
| `RunConsole` | `RunConsole.tsx` |

One component per file. Default export the main component. Helper sub-components stay in the same file only if they are small (under 40 lines combined) and private to that file.

### 3.3 React hook files

Hook files use `camelCase.ts` and the file name matches the hook name (which must start with `use`).

| Hook | File name |
|---|---|
| `useFactoryRuns` | `useFactoryRuns.ts` |
| `useRunEvents` | `useRunEvents.ts` |
| `useInView` | `useInView.ts` |

### 3.4 Utility and API files (frontend)

Use `kebab-case.ts`. Name describes the contents.

| Contents | File name |
|---|---|
| Task Factory API client | `factory-api.ts` |
| Display formatting helpers | `factory-format.ts` |
| Diff parsing | `parse-unified-diff.ts` |

Never name a file `utils.ts`, `helpers.ts`, `common.ts`, or `misc.ts`. These names mean "a junk drawer." Split into purpose-named files.

### 3.5 Type definition files (frontend)

Grouped domain files in `src/types/`: `factory.ts` for the Task Factory API shapes.

### 3.6 Test files

Frontend tests live under `apps/frontend/tests/`, mirroring the `src/` path, with a `.test.ts`/`.test.tsx` suffix. Pipeline tests live under `apps/harbor-pipeline/tests/` as `test_<module>.py`.

---

## 4. Variable naming

### 4.1 Be specific and complete

The name must tell you what the variable holds. No `data`, no `info`, no `temp`, no `item`, no `value`, no `result`, no `obj`, no `thing`.

```ts
// Good
const failedRuns = [...];
const selectedTask = ...;
const patchSizeBytes = 2_400;

// Bad
const data = [...];
const items = [...];          // items of what?
const size = 2_400;           // size of what, in what unit?
```

### 4.2 Booleans — always start with a yes/no prefix

| Prefix | Use for | Example |
|---|---|---|
| `is` | State of being | `isFinished`, `isLoading` |
| `has` | Possession | `hasEvidence`, `hasToken` |
| `can` | Permission/capability | `canCancelRun` |
| `should` | Conditional behavior | `shouldRetry` |

### 4.3 Collections — plural and specific

```ts
// Good
const tasks = [...];
const activeRuns = [...];

// Bad
const list = [...];
const data = [...];
```

### 4.4 Single items and loops

Never use single-letter or two-letter names. Even in `.map`/`.forEach`/`.filter` callbacks.

```ts
// Good
tasks.forEach((task, index) => { ... });
runs.map((run) => run.status);

// Bad
tasks.forEach((t, i) => { ... });
runs.map((x) => x.status);
```

### 4.5 Counts, identifiers, dates, durations

```ts
// Counts → end with "Count"
const taskCount = 6;

// Identifiers → end with "Id" (or "Slug" for slugs)
const runId = '...';
const taskSlug = 'click-duration-param-type';

// Date/time → end with "At" (instant) or "On" (calendar date)
const startedAt = '2026-06-15T10:30:00Z';

// Durations → ALWAYS include the unit in the name
const runTimeoutSeconds = 14_400;
const retryDelayMilliseconds = 500;
```

> **The duration-unit rule has prevented more bugs than almost any other rule. Enforce it ruthlessly.**

### 4.6 Constants in code

Truly fixed values use `UPPER_SNAKE_CASE`. Group related constants in an object that acts like an enum.

```ts
const MAXIMUM_LOG_LINE_CHARACTERS = 8192;

const RUN_STATUSES = {
  QUEUED: 'queued',
  RUNNING: 'running',
  SUCCEEDED: 'succeeded',
  FAILED: 'failed',
  CANCELLED: 'cancelled',
};
```

Magic strings sprinkled through the code are forbidden. If a literal value appears twice, it becomes a constant.

---

## 5. Function naming

### 5.1 Functions do something — start with a verb

```ts
// Good
function getTaskBySlug(taskSlug) { ... }
function parseUnifiedDiff(patch) { ... }
function formatReward(reward) { ... }

// Bad
function task(slug) { ... }       // is this a getter or a constructor?
function diff(patch) { ... }
```

### 5.2 Verb prefixes — use the most precise one

Use whatever verb fits best. The table below covers the common ones; it's guidance, not a closed allowlist.

| Verb | Meaning |
|---|---|
| `get` | Synchronous getter from memory or local computation |
| `fetch` | Asynchronous network call |
| `load` | Asynchronous read (disk, database), usually populates state |
| `create` | Make a new thing |
| `update` | Modify an existing thing |
| `delete` | Remove permanently |
| `validate` | Check correctness; returns boolean or throws |
| `calculate` | Returns a derived numeric value |
| `format` | Returns a presentation string |
| `parse` | String/raw input to structured value |
| `handle` | Event handler inside a component |
| `assert` | Throws if a condition is not met; no return value |
| `build` | Assembles a complex object or query from parts |
| `normalize` | Cleans or standardises a value without changing its meaning |
| `enqueue` | Push a job onto a queue |
| `is`, `has`, `can` | Returns a boolean |
| `to` | Conversion between types |

### 5.3 Async functions — do not suffix with "Async"

JavaScript convention assumes async if the function returns a Promise. The verb already implies it.

```ts
// Good
async function fetchRuns() { ... }

// Bad — redundant
async function fetchRunsAsync() { ... }
```

### 5.4 Event handlers vs prop callbacks (React)

- **Prop name** (what the parent passes in): starts with `on` — the event happens *on* this thing.
- **Handler implementation** (the function body): starts with `handle` — this function *handles* the event.

```tsx
function RunRow({ run }: { run: FactoryRun }) {
  const handleCancel = async () => {
    await cancelRun(run.id);
  };

  return <CancelButton onCancel={handleCancel} />;
}
```

Never name a prop `handleCancel` and never name an implementation `onCancel`.

---

## 6. TypeScript types and interfaces (frontend)

### 6.1 Casing

`PascalCase`. No `I` prefix on interfaces (anti-pattern from C#; not idiomatic TS).

```ts
// Good
type FactoryRunStatus = 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled';
interface FactoryTaskSummary { slug: string; ... }

// Bad
interface IFactoryTask { ... }   // I-prefix is C# baggage
type run_status = ...;           // wrong casing
```

### 6.2 Use `type` for unions, primitives, simple shapes. Use `interface` only for object shapes that may be extended.

### 6.3 Never use `any`. Avoid `unknown` unless you genuinely don't know.

If the type is complex, write it out. If it's external (from a library without types), declare a minimal local interface for the parts you use.

---

## 7. React components

### 7.1 Component names

Always `PascalCase`. The name describes **what it renders**, not how it's built.

```tsx
// Good
<TaskCatalog tasks={tasks} />
<RunConsole runId={runId} />

// Bad
<TaskComponent />                   // "Component" suffix tells us nothing
<Wrapper />                         // wraps what?
<MyButton />                        // "My" is noise
```

### 7.2 Props

`camelCase`. Boolean props follow the `is/has/can/should` rule. Event props follow the `on*` rule.

### 7.3 Custom hooks

Always start with `use`. Name describes what they return or do: `useFactoryRuns()`, `useRunEvents(runId)`. Never `useData()`, `useStuff()`, or `useGetRuns()`.

---

## 8. API URL paths

Lowercase, `kebab-case`, plural nouns for collections, versioned.

```
GET    /api/v1/health
GET    /api/v1/tasks
GET    /api/v1/tasks/{taskSlug}
GET    /api/v1/tasks/{taskSlug}/files/{fileKind}
GET    /api/v1/runs
POST   /api/v1/runs
GET    /api/v1/runs/{runId}
POST   /api/v1/runs/{runId}/cancel
GET    /api/v1/runs/{runId}/events      # Server-Sent Events
```

Path parameter names use `camelCase` matching the variable in code.

Action endpoints (verb after the resource) are fine and often clearer than forcing pure REST. `POST /runs/{runId}/cancel` is good; do not invent `PATCH /runs/{id}?action=cancel`.

---

## 9. JSON keys (requests and responses)

`camelCase`. Descriptive. No abbreviations.

**Response envelope** — use the same shape everywhere:

```json
{ "data": { ... }, "meta": { ... }, "error": null }
```

```json
{
  "data": null,
  "error": { "code": "QUEUE_FULL", "message": "The run queue is full. Try again shortly." }
}
```

Error codes: `UPPER_SNAKE_CASE`. Keep them stable, clients code against them.

---

## 10. Environment variables

`UPPER_SNAKE_CASE`. Prefix with the service or category; browser-exposed frontend variables must start with `NEXT_PUBLIC_`.

```
FACTORY_API_TOKEN=...
FACTORY_PORT=8000
FACTORY_RUN_TIMEOUT_SECONDS=14400

GEMINI_API_KEY=...
OPENAI_API_KEY=...

NEXT_PUBLIC_FACTORY_API_URL=http://localhost:8000
```

If a value varies between environments, or is secret, it goes in env. Never hard-code. Commit `.env.example` with every key and dummy values; never commit `.env`.

---

## 11. Git branches and commit messages

### 11.1 Branches

Format: `type/short-kebab-case-description`.

```
feat/run-console
fix/task-detail-diff-view
refactor/extract-run-queue
docs/pipeline-readme
```

### 11.2 Commit messages

[Conventional Commits](https://www.conventionalcommits.org) style.

```
feat(service): add run cancel endpoint
fix(frontend): keep log scroll position on reconnect
refactor(pipeline): split validator into lint and grading steps
```

Types: `feat`, `fix`, `refactor`, `perf`, `test`, `docs`, `style`, `chore`, `build`, `ci`, `revert`. Subject line: 72 characters or fewer, imperative, lowercase, no trailing period. Optional body after a blank line explains *why*, not *what*.

---

## 12. Anti-patterns to reject in code review

| Anti-pattern | Why it's wrong |
|---|---|
| `data`, `info`, `temp`, `value`, `result`, `thing`, `obj` | Tells the reader nothing |
| `array1`, `array2`, `list1` | Numbered names mean you couldn't think of real ones |
| `getData()`, `doStuff()`, `processIt()` | Verb but no subject |
| `flag = true` | What flag? |
| `i`, `j`, `k`, `c`, `x` even in lambdas | Spell the variable out |
| `myFunction`, `myComponent` | "My" adds no information |
| `utils.ts`, `helpers.ts`, `common.ts` | Junk drawers — split by purpose |
| Abbreviations: `mgr`, `cnt`, `tmp`, `cfg`, `usr`, `cmp` | Reader has to expand |
| Boolean without `is/has/can/should` prefix | Reads ambiguously |
| Mixed casing in same layer | Pick one per layer |
| Magic strings repeated across files | Move to a constants object |
| Duration variable without a unit suffix | Causes real bugs |
| `I` prefix on TypeScript interface | C# baggage, not idiomatic TS |
| `any` in TypeScript | Defeats the type system |
| File over 200 lines | Must be split |

---

## 13. Working in this repo (engineers and Claude Code)

1. Read sections 1, 2 and 3 fully. Skim the rest.
2. When unsure about a name, default to the longer, more readable option.
3. When a file approaches 180 lines, plan the split before adding more.
4. If a convention isn't covered here, propose an addition in the same pull request.

This document is living. Update it when a new convention decision is made.
