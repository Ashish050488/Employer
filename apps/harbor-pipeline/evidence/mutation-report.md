# Mutation Testing Report

Each mutant applies the reference solution and then breaks it in one place. A mutant is
**killed** when the task's grader gives it a reward below 1.0 (any feature test fails, or
any regression test fails). Surviving mutants are listed honestly below; most are
equivalent mutants (the change does not alter observable behaviour) or gaps in the tests.

- **Run ID**: `mutate-20261206T071251Z-994404`
- **Max mutants per task**: `40`
- **Grading**: `feature tests first; regression suite only when all feature tests pass`
- **Overall kill rate**: `0.9522` (199/209)

| Task | Category | Mutants | Killed | Survived | Invalid | Kill rate |
| --- | --- | --- | --- | --- | --- | --- |
| `click-duration-param-type` | `types` | 40 | 38 | 2 | 0 | 0.95 |
| `click-envvar-file-values` | `environment` | 21 | 20 | 1 | 0 | 0.9524 |
| `click-group-command-aliases` | `routing` | 30 | 30 | 0 | 0 | 1.0 |
| `click-help-option-sections` | `formatting` | 12 | 12 | 0 | 0 | 1.0 |
| `click-invoke-parameter-source` | `context` | 17 | 16 | 1 | 0 | 0.9412 |
| `click-mutually-exclusive-options` | `parsing` | 32 | 29 | 3 | 0 | 0.9062 |
| `click-prompt-max-attempts` | `termui` | 32 | 30 | 2 | 0 | 0.9375 |
| `click-runner-terminal-size` | `testing` | 25 | 24 | 1 | 0 | 0.96 |

## Kill rate by operator

| Operator | Killed / Total |
| --- | --- |
| `delete-raise` | 12 / 13 |
| `flip-boolean` | 24 / 28 |
| `flip-comparison` | 43 / 43 |
| `negate-condition` | 52 / 52 |
| `replace-return` | 22 / 23 |
| `revert-hunk` | 46 / 50 |

## Surviving mutants

- `click-duration-param-type` `replace-return` at `src/click/types.py:644`: return "Duration" -> return None
- `click-duration-param-type` `flip-boolean` at `src/click/types.py:601`: False -> True
- `click-envvar-file-values` `flip-boolean` at `src/click/core.py:3591`: and -> or
- `click-invoke-parameter-source` `delete-raise` at `src/click/core.py:901`: raise TypeError(
                "The given command does not -> pass
- `click-mutually-exclusive-options` `revert-hunk` at `src/click/core.py:3024`: Drop hunk 3/5 of src/click/core.py
- `click-mutually-exclusive-options` `flip-boolean` at `src/click/core.py:1428`: or -> and
- `click-mutually-exclusive-options` `flip-boolean` at `src/click/core.py:1424`: or -> and
- `click-prompt-max-attempts` `revert-hunk` at `src/click/termui.py:157`: Drop hunk 2/10 of src/click/termui.py
- `click-prompt-max-attempts` `revert-hunk` at `src/click/termui.py:173`: Drop hunk 3/10 of src/click/termui.py
- `click-runner-terminal-size` `revert-hunk` at `src/click/testing.py:690`: Drop hunk 9/10 of src/click/testing.py
