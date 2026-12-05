# Harbor Track 1 Validation Evidence

Generated from `evidence/runs.jsonl` (append-only, one line per trial).

- **Run ID**: `validate-20261205T185840Z-eab66f`
- **Foundation Repo**: `pallets/click`
- **Base Commit**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Execution Mode**: `local-worktree`
- **Repeat Trials per Agent**: `2`
- **Parallel Jobs**: `4`
- **Total Tasks**: `6`
- **Distinct Categories**: `environment, formatting, parsing, routing, termui, types`
- **All Harbor Lint Passed**: `True`
- **All `nop` Runs = 0.0**: `True`
- **All `oracle` Runs = 1.0**: `True`
- **Total Trial Time (s)**: `344.25`

| Task | Category | Generator | Lint | `nop` rewards | `oracle` rewards | Regression tests | Feature tests (oracle) | Mean trial s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `click-duration-param-type` | `types` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 5/5 | 13.4 |
| `click-envvar-file-values` | `environment` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 5/5 | 13.8 |
| `click-group-command-aliases` | `routing` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 3/3 | 14.4 |
| `click-help-option-sections` | `formatting` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 5/5 | 14.8 |
| `click-mutually-exclusive-options` | `parsing` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 5/5 | 15.0 |
| `click-prompt-max-attempts` | `termui` | `blueprint` | PASS | 0.0, 0.0 | 1.0, 1.0 | 2356 | 5/5 | 14.7 |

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
