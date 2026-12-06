# Demo Video Script (3–5 minutes)

Goal: show the factory running end to end, with nothing hand-edited. Record at 1080p with a
terminal font of at least 16 pt. Before recording:

- Docker Desktop / Engine is running and `make status` shows `docker_available: true`.
- The task images are warm (run `make validate` once beforehand) so builds do not stall on camera.
  Say on camera that images were pre-built.
- The factory service and dashboard are running: `make serve` in one terminal,
  `pnpm dev:frontend` in another, then open `http://localhost:3001/factory`.
- For a clean generation shot, move the committed samples aside (`mv tasks tasks.bak`) or generate
  into a scratch folder (`generate --output-dir /tmp/demo-tasks`).
- If any step is cut for time, say so in a caption. Do not splice in results from another run.

| # | Time | Shot | Narration (suggested) |
| --- | --- | --- | --- |
| 1 | 0:00–0:20 | Title card, then the README top section | "This is a Track 1 coding task factory. It reads pallets/click at release 8.5.1, commit cf19179, and produces verified Harbor 0.25 feature-development tasks automatically." |
| 2 | 0:20–0:45 | Terminal: `make status` (or `bash scripts/docker-run.sh status`) | "Status confirms Docker is up, the base commit is pinned to a full 40-character SHA, and which tasks exist. Everything also runs inside the pipeline's own Docker image with the host socket mounted." |
| 3 | 0:45–1:00 | Mermaid diagram from `docs/technical-explanation.md` | "The pipeline: read the codebase, propose a feature with an LLM or a verified blueprint, reject anything that already exists upstream or duplicates an earlier task, build it in an isolated git worktree, package it, then validate it in Harbor." |
| 4 | 1:00–1:50 | Terminal: `bash scripts/run-all.sh` with `COUNT=8 REPEAT=2`. Speed up the waiting parts 4–8x and caption "sped up" | "One command runs everything. Watch generate: each feature's tests must fail on the untouched base and pass after the reference change, otherwise the attempt is discarded. Here a proposal is rejected by the novelty guard." (Point at a `[warn]` or rejection line only if one appears in this run.) |
| 5 | 1:50–2:30 | Editor: `tasks/click-mutually-exclusive-options/` tree → `instruction.md` → `task.toml` (highlight `base_commit`, `license`) → `environment/Dockerfile` → `solution/solution.patch` → `tests/fail_to_pass.json`, `pass_to_pass.json`, `test.sh`, `grade.py` | "This is one package. The instruction is the only thing the agent sees: API, semantics, error types. task.toml records the repo, full base commit and licence. The Dockerfile rebuilds click at that commit. The solution is a real git diff. Tests are SWE-bench-style fail-to-pass and pass-to-pass lists, and grade.py applies the spec's reward formula." |
| 6 | 2:30–3:10 | Terminal: `make harbor-nop TASK=click-mutually-exclusive-options`, then `make harbor-oracle ...`, then `find jobs/manual-* -name reward.txt -exec sh -c 'echo "$1: $(cat "$1")"' _ {} \;` | "These are the spec's exact commands. nop leaves the repo untouched: reward 0.0, because the feature tests fail while regressions pass. oracle applies the reference patch: reward 1.0." |
| 7 | 3:10–3:40 | `evidence/evidence.md` table, then `tail -n 3 evidence/runs.jsonl` | "Validation repeats each pass, two trials here, for every task, and records lint, nop and oracle rewards. All tasks: nop 0.0, oracle 1.0, lint clean." (Read the actual values from screen.) |
| 8 | 3:40–4:10 | `evidence/mutation-report.md` | "nop and oracle don't prove the tests are strong, so we mutation-test. Broken versions of each reference solution are graded with the same tests, and the report shows how many mutants are killed." (State the real kill rate shown. If any mutant survives, say so and say what it means.) |
| 9 | 4:10–4:40 | Browser: `http://localhost:3001/factory` → Tasks → open one task (Solution patch tab) → Runs → New run (`validate`, repeat 1) → live console | "The dashboard is the product around the pipeline. Overview shows the evidence: eight tasks in eight categories, nop 0.0, oracle 1.0, and the mutation kill rate. Each task page shows the instruction, the reference patch and the tests. I can start a run here and watch its log stream live." |
| 10 | 4:40–5:00 | `docs/upstream-novelty-check.md` and `docs/submission-checklist.md` | "We checked click's main branch and changelog: none of these features exists upstream. Aliases and mutually exclusive options were explicitly declined by maintainers. Docs, evidence and every tool and model we used are declared in the repo. Thanks." |

## Fallback if Docker is slow on recording day

Show `validate --local-only` and state that this mode grades in git worktrees, not in Harbor. Then
show the most recent Docker evidence from `evidence/runs.jsonl` with its timestamp. Never present
local-worktree numbers as Harbor results.
