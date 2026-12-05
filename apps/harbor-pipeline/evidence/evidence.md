# Harbor Track 1 Validation Evidence

Generated from `evidence/runs.jsonl` (append-only, one line per trial).

- **Run ID**: `validate-20261205T194739Z-458a84`
- **Foundation Repo**: `pallets/click`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Execution Mode**: `local-worktree`
- **Repeat Trials per Agent**: `2`
- **Parallel Jobs**: `4`
- **Total Tasks**: `8`
- **Distinct Categories**: `context, environment, formatting, parsing, routing, termui, testing, types`
- **All Harbor Lint Passed**: `True`
- **All `nop` Runs = 0.0**: `True`
- **All `oracle` Runs = 1.0**: `True`
- **Total Trial Time (s)**: `427.93`

| Task | Category | Generator | Lint | `nop` rewards | `oracle` rewards | Regression tests | Feature tests (oracle) | Mean trial s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `click-duration-param-type` | `types` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 7/7 | 12.5 |
| `click-envvar-file-values` | `environment` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 6/6 | 12.9 |
| `click-group-command-aliases` | `routing` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 4/4 | 13.2 |
| `click-help-option-sections` | `formatting` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 5/5 | 13.4 |
| `click-invoke-parameter-source` | `context` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 6/6 | 13.7 |
| `click-mutually-exclusive-options` | `parsing` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 7/7 | 14.2 |
| `click-prompt-max-attempts` | `termui` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 5/5 | 13.6 |
| `click-runner-terminal-size` | `testing` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 5/5 | 13.6 |

## Failed trials

None in this run.

## Validation history (all runs in `evidence/runs.jsonl`)

Failed runs are kept on purpose: they document defects the pipeline caught and the
repairs that followed. Generation-time rejections are in `evidence/generation.jsonl`.

| Run | Mode | Trials | Unexpected | Details |
| --- | --- | --- | --- | --- |
| `validate-20261205T181953Z-689336` | `local-worktree` | 24 | 4 | `click-envvar-file-values`: oracle#1 reward=0.0 regression_passed=False, oracle#2 reward=0.0 regression_passed=False; `click-help-option-sections`: oracle#1 reward=0.0 regression_passed=False, oracle#2 reward=0.0 regression_passed=False |
| `validate-20261205T182333Z-d93ce4` | `local-worktree` | 24 | 0 | - |
| `validate-20261205T182926Z-5f2d4a` | `local-worktree` | 24 | 0 | - |
| `validate-20261205T183702Z-aae4b2` | `local-worktree` | 24 | 0 | - |
| `validate-20261205T184352Z-c2a744` | `local-worktree` | 24 | 0 | - |
| `validate-20261205T185840Z-eab66f` | `local-worktree` | 24 | 0 | - |
| `validate-20261205T193421Z-f127b6` | `local-worktree` | 32 | 0 | - |
| `validate-20261205T193949Z-ea9a9e` | `local-worktree` | 16 | 3 | `click-invoke-parameter-source`: oracle#1 reward=0.0 regression_passed=True; `click-mutually-exclusive-options`: nop#1 reward=None regression_passed=None, oracle#1 reward=0.0 regression_passed=False |
| `validate-20261205T194051Z-8ad8c0` | `local-worktree` | 32 | 2 | `click-invoke-parameter-source`: oracle#1 reward=None regression_passed=None; `click-mutually-exclusive-options`: oracle#1 reward=None regression_passed=None |
| `validate-20261205T194739Z-458a84` | `local-worktree` | 32 | 0 | - |
