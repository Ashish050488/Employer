# Upstream Novelty Check (pallets/click)

The spec says "Generated features must not exist upstream." The pipeline's automated guard
(`novelty.py`) checks proposals against the base commit: exported symbols and the last 40 commit
subjects. This document adds a manual check against click's **latest `main` and releases**, which
the automated guard cannot see.

**Checked on:** 2026-12-05, using the GitHub API (`gh`) and raw files from `main`.

| Item | Value |
| --- | --- |
| Base used by the tasks | tag `8.5.1` → `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (annotated tag, verified) |
| Latest release | **8.5.1** (GitHub release 2026-11-06; `CHANGES.md` says "Released 2026-11-09"). Earlier: 8.5.0 (2026-08-27), 8.4.2 (2026-06-26) |
| `main` HEAD checked | `08b803cf` (2026-11-16). Top changelog section: "Version 8.6.0, Unreleased" |
| Changelog | <https://github.com/pallets/click/blob/main/CHANGES.md> (it has replaced `CHANGES.rst`, which now returns 404) |
| Method | Read `CHANGES.md` and grepped `src/click/{types,core,decorators,__init__,termui,testing,shell_completion,formatting}.py` on `main` for `duration`, `timedelta`, `mutually`, `exclusive`, `alias` |

---

## Verdicts for the generated tasks

### `click-duration-param-type`: **not upstream** ✅

- `main` has no `Duration`, `DURATION` or `timedelta` in source. No `CHANGES.md` entry in any
  version, including unreleased 8.6.0.
- Related history: [#603 "Add Date-related parameter types"](https://github.com/pallets/click/issues/603)
  (closed 2016). Click later gained `DateTime` but never a duration type. The thread points to the
  third-party `click-datetime` package. No duration-type PR was found.

### `click-mutually-exclusive-options`: **not upstream, declined by maintainers** ✅

- `main` has no `mutually` or `exclusive` in source. No `CHANGES.md` entry for 8.2–8.6.
- Requests closed without being implemented:
  [#257](https://github.com/pallets/click/issues/257) (2015),
  [#509](https://github.com/pallets/click/issues/509) (2016),
  [#1137](https://github.com/pallets/click/issues/1137) (2018),
  [#2252 "Click Should Support Mutually Exclusive Options"](https://github.com/pallets/click/issues/2252)
  (closed 2022-04-11; the maintainer points to the cloup and click-option-group extensions),
  [#2342 "Add mutually exclusive and mutually dependent options"](https://github.com/pallets/click/issues/2342)
  (closed 2022-08-22, **not planned**).
- Still open but different: [#373](https://github.com/pallets/click/issues/373) (argparse-style
  help *sections*, which is visual grouping, not exclusivity).

### `click-group-command-aliases`: **not upstream, declined by maintainers** ✅

- `main` `core.py`/`decorators.py` have no `aliases` parameter. The only "Alias" hit is the
  docstring "Alias for :meth:`main`". The `AliasedGroup` mentions in `CHANGES.md` refer to old fixes
  of the documentation example pattern, not a core feature.
- Related: [#28 "Command aliases"](https://github.com/pallets/click/issues/28) (2014, closed),
  [#1346 "Command aliases (again)"](https://github.com/pallets/click/issues/1346) (closed 2019: "I
  don't plan to add this feature to Click itself at this time, as it is already covered by
  overridable APIs."), [#1674](https://github.com/pallets/click/issues/1674) and
  [PR #1675 "Integrate alias feature into core"](https://github.com/pallets/click/pull/1675)
  (closed **unmerged** 2020-09-27). Docs-only PRs (#1331 merged; #3231, #3398 closed) changed only
  the example.

### `click-runner-terminal-size`: **not upstream** ✅

- Checked on 2026-12-06 with `git grep -F` in the local clone against `8.5.1`, `8.5.0`, `8.4.2`,
  `origin/stable` and `origin/main` (`08b803c`): no `self.terminal_size` or `terminal_size: tuple` in
  `src/`. These are the task's novelty markers, and the automated guard logs the same check in
  `evidence/generation.jsonl`.
- The closest upstream change is 8.6.0's `CliRunner.invoke(context_settings=...)` (PR #3896). It
  only reaches the `Context` of one call. The task asks for a runner-level `(columns, lines)` that
  also replaces `shutil.get_terminal_size()`, sets `COLUMNS`/`LINES`, and is restored afterwards
  ([#1997](https://github.com/pallets/click/issues/1997)).

### `click-invoke-parameter-source`: **not upstream** ✅

- Same check: no `ParameterSource.INVOKE` or `INVOKE = enum` in `src/` on any of those refs.
  `ParameterSource` on `main` still has the five 8.3.3 members.
- Related: [#2753](https://github.com/pallets/click/issues/2753). The task is framed as new
  behaviour (a new enum member plus source tracking for programmatic invocation), not as a fix to
  existing behaviour.

Implication: all of these features are realistic (users have asked for them repeatedly) and absent
from upstream, so a model cannot have memorised a reference implementation from click's history.
Because two were declined, an agent cannot simply copy an upstream design either. It has to follow
`instruction.md`.

---

## Candidate new features (open issues, one per subsystem)

Each is open as of 2026-12-05, has no merged implementation on `main`, and can be tested
deterministically with pytest and `CliRunner` (no network). Several of these issues attracted
AI-generated PRs that maintainers closed unmerged. That confirms the gap is real, and those PRs are
public, so instructions should specify behaviour more precisely than they did.

| Area | Issue | Proposed task scope |
| --- | --- | --- |
| **Help formatting** | [#3652](https://github.com/pallets/click/issues/3652) (duplicate of open [#2778](https://github.com/pallets/click/issues/2778)): append `...` to metavars when `multiple=True` | Opt-in setting (Option flag or context setting) that renders `--tag TEXT...` in help for `multiple=True` options and `nargs=-1` arguments. Alternatives: [#2679](https://github.com/pallets/click/issues/2679) (hide the `IntRange` range text in help) and [#2683](https://github.com/pallets/click/issues/2683) (`%(prog)s` substitution in help/epilog) |
| **termui / echo** | [#3022](https://github.com/pallets/click/issues/3022): honour `NO_COLOR` / `FORCE_COLOR` | When `color=None`, `echo`/`secho`/`style` output strips ANSI if `NO_COLOR` is set and keeps it if `FORCE_COLOR` is set, even on a non-TTY. Precedence rules for an explicit `color=` argument. Testable via `CliRunner(env=...)` |
| **CliRunner / testing** | [#1997](https://github.com/pallets/click/issues/1997): test output depends on terminal width | `CliRunner(terminal_width=N)` default so help wrapping in `result.output` is deterministic. Must go beyond 8.6.0's per-invoke `context_settings` (#2110 / PR #3896), for example a runner-level default that also sets `COLUMNS` for `get_terminal_size` |
| **Environment variables** | [#3914](https://github.com/pallets/click/issues/3914): `show_envvar=True` drops the env var from error messages under `auto_envvar_prefix` | Error hints and help include the derived `PREFIX_NAME` variable. Note: this is closer to a behaviour fix, so frame it as a feature ("show resolved env var names in errors") and avoid bug-fix framing, which the spec excludes |
| **Shell completion** | [#2847](https://github.com/pallets/click/issues/2847): completing `--opt=partial` | `ShellComplete.get_completions` handles `--opt=value` tokens and returns value completions with the `--opt=` prefix. Testable without a shell. Alternative: [#2614](https://github.com/pallets/click/issues/2614) (don't evaluate default callbacks during completion) |
| **Context** | [#2753](https://github.com/pallets/click/issues/2753): `get_parameter_source` with `ctx.invoke` / `ctx.forward` | `Context.invoke` records `ParameterSource.DEFAULT` for filled defaults and a source for explicit kwargs, so `get_parameter_source` works on invoked commands. Alternative: [#2783](https://github.com/pallets/click/issues/2783) (attach dynamic parameters to a context) |

The best fits for the "feature, not bug fix" rule are #3652/#2778, #3022, #1997 and #2753.
#1997 and #2753 are now tasks (`click-runner-terminal-size`, `click-invoke-parameter-source`).
#3914 and #2847 read as defects upstream and need careful framing.

## Not verified

- The click.palletsprojects.com documentation pages were not opened. Verdicts rest on `main`
  source plus `CHANGES.md`, the authoritative changelog.
- GitHub Discussions and branches other than `main` (e.g. `stable`, parser rewrite branches) were
  not searched.
- The "rejected AI PR" associations (#3839, #3845, #3815, #3863, #3790) were matched by title and
  search, not by reading each PR's linked-issue metadata.
