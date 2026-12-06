# Task Quality Audit: Fairness and Clarity

**Date:** 2026-12-06 · **Scope:** every task in `tasks/` · **Source of truth:** `src/harbor_pipeline/blueprints.py`

The spec calls `instruction.md` "the complete requirement document; the only file visible to the
AI coding system". This audit checks each task against that rule. `instruction.md` was compared
with `tests/test_feature_*.py`, assertion by assertion, in both directions:

- **Unfair test (U):** an assertion checks something the instruction does not state clearly, such
  as exact message text, formatting, exception type, ordering, defaults, edge cases, public names
  or parameter names. An engineer who reads only `instruction.md` could fail it.
- **Weak spot (W):** the instruction states a requirement that no test checks.
- **Leak (L):** the instruction mentions the tests or the patch, or gives away the solution.
- **Trap (T):** a pass-to-pass regression test would fail on a reasonable implementation that
  follows the instruction.

Each fix was made in `blueprints.py` (instruction text, test code or both). The tasks were then
regenerated with `run-all`. No file under `tasks/` was edited by hand. Where a test pinned
something the instruction left open, the instruction was made precise. No test needed loosening:
none pinned whitespace, column layout or full message strings beyond what the instruction gives.

Numbers in the "after" column come from the run recorded in section 9.

---

## 1. `click-duration-param-type` (types)

| # | Kind | Finding | Fix |
| --- | --- | --- | --- |
| 1 | U | `shell_complete` test required `"5s"` among the completions for `"5"`. The instruction only said "suggestions filtered by `incomplete`", so a valid implementation with other suggestions (or none) failed | Instruction now lists the fixed suggestions `500ms, 5s, 30s, 5m, 1h, 24h`, in order, filtered by prefix. The test checks the exact filtered list for `"5"`, `""` and `"9"` |
| 2 | U | `"-1m30s"` must equal −90 s, but the instruction did not say whether the sign applies to the whole expression or to the first token (−60 + 30) | Instruction: "The sign applies to the whole expression, so `"-1m30s"` is minus 90 seconds." |
| 3 | W | Case-insensitivity, surrounding whitespace, leading `+` and decimal amounts (`1.5h`) were stated but not tested | New test `test_duration_case_whitespace_and_plus_sign` |
| 4 | W | Rejecting values that are neither `str` nor `timedelta`, and checking bounds on `timedelta` input, were stated but not tested | Instruction gives the integer `5` as an example and says bounds also apply to `timedelta` input. New assertions use `pytest.raises(click.BadParameter)`, plus a test for inclusive bounds and for the `click.types` exports |
| 5 | W | `to_info_dict` test reads `info["name"]`, which the instruction did not mention | Instruction notes the keys every `ParamType` already reports, such as `"name"` |
| 6 | - | Error message text is not asserted, only exit code 2 / `BadParameter` | None needed |

**Verdict:** fair after the fixes. The completion contract was the one real ambiguity.

## 2. `click-mutually-exclusive-options` (parsing)

| # | Kind | Finding | Fix |
| --- | --- | --- | --- |
| 1 | U | Tests require the error output to contain `--json` and `--yaml`. The instruction said only "a message naming both conflicting options", so naming them by parameter name (`as_json`) would fail | Instruction: the message must contain `mutually exclusive` and name both options by their first declared flag (`option.opts[0]`) |
| 2 | U | A test references `--no-color` (the secondary flag of a boolean switch) and expects `--quiet` to conflict when the reference was `-q`. The instruction only gave `--yaml` / `-y` as examples | Instruction: any flag string, including short and secondary flags, identifies the whole option, and using any of its flags counts |
| 3 | T | Storing the new attribute in `Option.to_info_dict()` would break upstream `test_info_dict` tests, which are part of pass-to-pass and zero the reward. The instruction did not warn about this, although two sibling tasks did | Instruction: `to_info_dict()` output must stay unchanged |
| 4 | W | `PROMPT` as a conflicting source and `DEFAULT_MAP` as a non-conflicting source were stated but not tested | New test `test_mutually_exclusive_prompt_and_default_map_sources` |
| 5 | W | The `tuple` storage and the default for `None` were not tested. Unknown references and self-references were not specified. Three `or`→`and` mutants survived in that code | Instruction: `()` for `None`; unknown references and self-references are ignored. New test `test_mutually_exclusive_attribute_and_ignored_references` |

**Verdict:** fair after the fixes. Findings 1–3 could each have cost a correct implementation the
task.

## 3. `click-group-command-aliases` (routing)

| # | Kind | Finding | Fix |
| --- | --- | --- | --- |
| 1 | U | After a failed `add_command(other, aliases=["rm"])`, the next assertions assume `other` was not half-registered. Atomicity was not stated | Instruction: every check runs before anything is registered; a call that raises leaves the group unchanged. Tested directly (`"other" not in cli.commands`, partially valid alias list) |
| 2 | W | An alias equal to the command's own name was stated but not tested | Added |
| 3 | W | `get_command`, `list_commands` and `resolve_command` were stated by name but only tested indirectly through `--help` and invocation | New test `test_get_command_and_list_commands_with_aliases` calls them directly |
| 4 | - | The help test checks only that `st` is not a top-level entry (`"\n  st "`), not the exact layout | None needed |

**Verdict:** fair. The instruction's "mapping on the `Group` instance" has no required name, and no
test depends on one.

## 4. `click-help-option-sections` (formatting)

| # | Kind | Finding | Fix |
| --- | --- | --- | --- |
| 1 | U (minor) | "Declaration order" could be read as source order of the decorators (bottom-up application) instead of `command.params` order | Instruction: the order of `command.params`, which is top to bottom for decorators |
| 2 | W | Non-string `help_section` values must raise `ValueError` (stated), but only `""` and `"   "` were tested | Test adds `5` and `["Network"]` |
| 3 | - | Tests check headings with `output.index("Network:")` and block membership. They do not pin column widths or whitespace | None needed |

**Verdict:** fair. This was already the most precisely specified task.

## 5. `click-prompt-max-attempts` (termui)

| # | Kind | Finding | Fix |
| --- | --- | --- | --- |
| 1 | T | Adding `prompt_max_attempts` to `Option.to_info_dict()` would break upstream pass-to-pass tests. Not mentioned | Instruction: `to_info_dict()` output must stay unchanged |
| 2 | - | Tests assert `Too many invalid attempts.` (given verbatim), `Aborted!` and exit code 1 (both stated), and existing click messages (`is not a valid integer`, `Error: invalid input`, `The two entered values do not match.`) that the instruction says are "still printed" | None needed |
| 3 | - | Validation is called outside a runner with no stdin. The instruction says `ValueError` is raised "before any input is read" | None needed |

**Verdict:** fair after the fix. The two surviving mutants drop type-only `@overload` signatures,
so they are equivalent.

## 6. `click-envvar-file-values` (environment)

| # | Kind | Finding | Fix |
| --- | --- | --- | --- |
| 1 | U (minor) | The automatic variable `<auto_envvar_prefix>_<NAME>` did not say how `NAME` is formed | Instruction: the option name upper-cased, as click already does |
| 2 | W | "`NAME` set to an empty value falls through to `NAME_FILE`" and "exactly one trailing line ending is removed" were stated but not tested | New test `test_envvar_file_empty_variable_extra_newlines_and_candidate_order` (file `abc\n\n` gives `'abc\n'`) |
| 3 | W | The order across several candidates (an earlier candidate's file beats a later candidate's direct value) was implied but neither stated nor tested | Stated explicitly and tested |

**Verdict:** fair. The `to_info_dict` warning was already present.

## 7. Cross-cutting checks

- **Leaks:** no instruction mentions tests, test files, the patch or the grader. "Existing tooling
  compares it exactly" (the `to_info_dict` note) states a compatibility constraint without naming
  any test.
- **Hidden requirements from pass-to-pass:** the main risk across tasks was `to_info_dict()`. Every
  task that adds an `Option` attribute now states that the output must stay unchanged.
- **Exit codes and exception types:** every asserted exit code (1 or 2) and exception type
  (`ValueError`, `click.BadParameter`, `click.UsageError`, `click.Abort`) is named in its
  instruction.

## 8. New tasks added in this pass

Both were written to the same standard from the start. Every asserted behaviour is stated in the
instruction, including precedence rules, validation errors and restoration.

| Slug | Category | What it asks |
| --- | --- | --- |
| `click-runner-terminal-size` | testing | `CliRunner(terminal_size=(columns, lines))`, overridable per `invoke()`/`isolation()` call. While active: `shutil.get_terminal_size()` returns the size, `COLUMNS`/`LINES` are set (explicit `env` wins), and help is laid out for `columns` (identical to `terminal_width=columns`). Everything is restored afterwards, even on error. Strict `ValueError` validation |
| `click-invoke-parameter-source` | context | New `ParameterSource.INVOKE` (placed after `COMMANDLINE`). `ctx.invoke(command, ...)` records `INVOKE` for passed keywords and `DEFAULT_MAP`/`DEFAULT` for filled-in values. `ctx.forward()` keeps the parent's source for copied values. Plain-callback invocation and the caller's sources are unchanged |

Upstream checks are recorded in [upstream-novelty-check.md](upstream-novelty-check.md).

## 9. Results after regeneration

Command: `python -m harbor_pipeline run-all --count 8 --mode blueprint --local-only --repeat 2 --jobs 4`
(validation run `validate-20261205T194739Z-458a84`, mutation run `mutate-20261205T194928Z-fceb1f`).
Every task's feature tests failed on the base commit and passed with the reference solution, and
every solution passed the full regression suite at generation time (2,356 tests then; 2,329 after the Linux portability fix). `harbor lint tasks/*`
exits 0.

| Task | Category | Feature tests before → after | nop | oracle | Kill rate before → after |
| --- | --- | --- | --- | --- | --- |
| `click-duration-param-type` | types | 5 → 7 | 0.0, 0.0 | 1.0, 1.0 | 0.95 → 0.95 |
| `click-envvar-file-values` | environment | 5 → 6 | 0.0, 0.0 | 1.0, 1.0 | 0.952 → 0.952 |
| `click-group-command-aliases` | routing | 3 → 4 | 0.0, 0.0 | 1.0, 1.0 | 1.0 → 1.0 |
| `click-help-option-sections` | formatting | 5 → 5 | 0.0, 0.0 | 1.0, 1.0 | 1.0 → 1.0 |
| `click-mutually-exclusive-options` | parsing | 5 → 7 | 0.0, 0.0 | 1.0, 1.0 | 0.875 → 0.906 |
| `click-prompt-max-attempts` | termui | 5 → 5 | 0.0, 0.0 | 1.0, 1.0 | 0.9375 → 0.9375 |
| `click-runner-terminal-size` (new) | testing | 5 | 0.0, 0.0 | 1.0, 1.0 | 0.96 |
| `click-invoke-parameter-source` (new) | context | 6 | 0.0, 0.0 | 1.0, 1.0 | 0.941 |
| **Overall** | 8 categories | | | | **0.946 (158/167) → 0.952 (199/209)** |

The new feature tests add assertions inside existing test functions, so several kill rates did not
move. The surviving mutants that stayed are equivalent (type-only overloads, a `__repr__`, an
initial flag value that no input can observe) or sit in fallback branches that no input reaches.
Each new task has one surviving mutant, and both are equivalent:

- `click-runner-terminal-size`: dropping the up-front `_check_terminal_size()` call in `invoke()`.
  `isolation()` validates again before anything is patched, so `ValueError` is still raised.
- `click-invoke-parameter-source`: deleting `raise TypeError` for a command without a callback.
  The code then calls `None`, which raises `TypeError` anyway.

One run during this pass crashed two trials, because the factory service started a parallel
`validate` that used the same worktree paths. That run is recorded as failure case 5 in
[validation-evidence.md](validation-evidence.md#from-the-final-run).
