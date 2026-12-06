# Extracting a Standalone Repository

The spec asks for a "clean repository containing complete setup and execution instructions". On the
`feat/task-factory-product` branch the repository already holds only the Task Factory: the pipeline
(`apps/harbor-pipeline/`) and its dashboard (`apps/frontend/`). The unrelated JobMesh app was
removed. If you want to submit the pipeline alone, everything it needs is inside its folder
(source, tasks, evidence, docs, Dockerfile, scripts), so it can be split out with its history.

## Option A: `git subtree split` (keeps history)

```bash
# From the monorepo root, on a clean working tree with everything committed
git subtree split --prefix apps/harbor-pipeline -b harbor-pipeline-standalone

# Create the new repository and pull the split branch into it
mkdir ../harbor-click-task-factory && cd ../harbor-click-task-factory
git init -b main
git pull ../Employer harbor-pipeline-standalone      # path to the monorepo

# Publish
git remote add origin git@github.com:<you>/harbor-click-task-factory.git
git push -u origin main
```

The split branch contains only commits that touched `apps/harbor-pipeline/`, with paths rewritten
to the repository root. `git filter-repo --subdirectory-filter apps/harbor-pipeline` gives the same
result and is faster on large histories.

## Option B: plain copy (no history)

```bash
rsync -a --exclude .venv --exclude .cache --exclude jobs --exclude '__pycache__' \
  apps/harbor-pipeline/ ../harbor-click-task-factory/
cd ../harbor-click-task-factory && git init -b main && git add -A && git commit -m "feat: initial import of harbor task factory"
```

## After extracting

1. **Add a `.gitignore`.** The ignore rules currently live in the monorepo root. Put these in the
   new repo's root:

   ```gitignore
   .venv/
   __pycache__/
   .pytest_cache/
   .cache/
   jobs/
   logs/
   .env
   ```

2. **Add a `LICENSE`** for the pipeline code. Generated tasks already record click's BSD-3-Clause
   licence in each `task.toml`.
3. **Fix monorepo-relative references.** The README's links to the web view
   (`apps/frontend`, route `/harbor`) point outside this folder. Either drop them or note that the
   dashboard lives in the original repository. Task packages are already named `task-factory/<slug>`.
4. **Check from a fresh clone:**

   ```bash
   git clone <new-repo-url> && cd harbor-click-task-factory
   bash scripts/setup.sh && make test && make validate
   bash scripts/docker-run.sh run-all   # the standardized Docker path judges will use
   ```

5. Put the new repository URL in the submission form and in `docs/submission-checklist.md`.
