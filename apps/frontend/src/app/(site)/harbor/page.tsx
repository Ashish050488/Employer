import fs from 'node:fs';
import path from 'node:path';
import type { Metadata } from 'next';
import LandingFooter from '@/components/landing/LandingFooter';
import LandingNav from '@/components/landing/LandingNav';

export const dynamic = 'force-dynamic';

export const metadata: Metadata = {
  title: 'Harbor Track 1 Tasks',
  description:
    'Generated Harbor 0.25.x coding tasks, reference patches, and fail-to-pass verification evidence for pallets/click.',
};

interface TrialRun {
  agent: string;
  trial_index: number;
  reward: number | null;
  regression_passed: boolean | null;
  feature_passed: number | null;
  feature_total: number | null;
  passed_expectation: boolean;
  mode: string;
}

interface TaskEvidence {
  slug: string;
  base_commit: string;
  category: string;
  difficulty: string;
  lint_passed: boolean;
  lint_errors: string[];
  nop_runs: TrialRun[];
  oracle_runs: TrialRun[];
  repeatable_nop_zero: boolean;
  repeatable_oracle_one: boolean;
}

interface EvidenceReport {
  generated_at: string;
  foundation_repo: string;
  base_commit: string;
  execution_mode: string;
  docker_available: boolean;
  repeat_trials: number;
  total_tasks: number;
  distinct_categories: string[];
  all_lint_passed: boolean;
  all_nop_zero: boolean;
  all_oracle_one: boolean;
  tasks: TaskEvidence[];
}

interface LoadedTask {
  slug: string;
  instruction: string;
  patch: string;
  taskToml: string;
  failToPass: string[];
  passToPassCount: number;
  evidence?: TaskEvidence;
}

function resolvePipelineDir(): string {
  const candidates = [
    path.resolve(process.cwd(), '../harbor-pipeline'),
    path.resolve(process.cwd(), 'apps/harbor-pipeline'),
  ];
  for (const dir of candidates) {
    if (fs.existsSync(dir)) return dir;
  }
  return candidates[0];
}

function loadHarborState(): {
  evidence: EvidenceReport | null;
  tasks: LoadedTask[];
} {
  const pipelineDir = resolvePipelineDir();
  const evidencePath = path.join(pipelineDir, 'evidence', 'evidence.json');
  const tasksDir = path.join(pipelineDir, 'tasks');

  let evidence: EvidenceReport | null = null;
  if (fs.existsSync(evidencePath)) {
    try {
      evidence = JSON.parse(fs.readFileSync(evidencePath, 'utf-8')) as EvidenceReport;
    } catch {
      evidence = null;
    }
  }

  const evidenceBySlug = new Map<string, TaskEvidence>(
    (evidence?.tasks ?? []).map((t) => [t.slug, t]),
  );

  const tasks: LoadedTask[] = [];
  if (fs.existsSync(tasksDir)) {
    for (const entry of fs.readdirSync(tasksDir, { withFileTypes: true })) {
      if (!entry.isDirectory()) continue;
      const taskPath = path.join(tasksDir, entry.name);
      const instrPath = path.join(taskPath, 'instruction.md');
      const patchPath = path.join(taskPath, 'solution', 'solution.patch');
      const tomlPath = path.join(taskPath, 'task.toml');
      const f2pPath = path.join(taskPath, 'tests', 'fail_to_pass.json');
      const p2pPath = path.join(taskPath, 'tests', 'pass_to_pass.json');

      if (!fs.existsSync(tomlPath)) continue;

      const instruction = fs.existsSync(instrPath)
        ? fs.readFileSync(instrPath, 'utf-8')
        : '';
      const patch = fs.existsSync(patchPath)
        ? fs.readFileSync(patchPath, 'utf-8')
        : '';
      const taskToml = fs.readFileSync(tomlPath, 'utf-8');
      const failToPass = fs.existsSync(f2pPath)
        ? (JSON.parse(fs.readFileSync(f2pPath, 'utf-8')) as string[])
        : [];
      const passToPass = fs.existsSync(p2pPath)
        ? (JSON.parse(fs.readFileSync(p2pPath, 'utf-8')) as string[])
        : [];

      tasks.push({
        slug: entry.name,
        instruction,
        patch,
        taskToml,
        failToPass,
        passToPassCount: passToPass.length,
        evidence: evidenceBySlug.get(entry.name),
      });
    }
  }

  return { evidence, tasks };
}

export default function HarborPage() {
  const { evidence, tasks } = loadHarborState();

  return (
    <div className="hm-root min-h-screen bg-[#09090B] text-zinc-100">
      <LandingNav />
      <main className="mx-auto max-w-6xl px-6 pt-28 pb-20">
        <div className="mb-10 border-b border-zinc-800 pb-8">
          <p className="hm-mono text-xs uppercase tracking-[0.2em] text-zinc-400">
            Track 1 · Harbor 0.25.x Pipeline
          </p>
          <h1 className="mt-3 text-4xl font-normal tracking-tight text-white">
            Generated Coding Tasks &amp; Verification Evidence
          </h1>
          <p className="mt-3 max-w-3xl text-sm leading-relaxed text-zinc-400">
            Automated task specification, reference patch, and fail-to-pass test suite
            generation targeting <code className="text-zinc-200">pallets/click</code> at a
            verified release commit.
          </p>
        </div>

        {evidence ? (
          <section className="mb-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-zinc-800 bg-zinc-950/70 p-4">
              <p className="hm-mono text-xs text-zinc-400">Foundation</p>
              <p className="mt-1 text-lg font-medium text-white">
                {evidence.foundation_repo}
              </p>
              <p className="hm-mono mt-1 truncate text-xs text-zinc-500">
                {evidence.base_commit}
              </p>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-zinc-950/70 p-4">
              <p className="hm-mono text-xs text-zinc-400">Tasks &amp; Diversity</p>
              <p className="mt-1 text-lg font-medium text-white">
                {evidence.total_tasks} tasks · {evidence.distinct_categories.length} categories
              </p>
              <p className="hm-mono mt-1 text-xs text-zinc-500">
                {evidence.distinct_categories.join(', ')}
              </p>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-zinc-950/70 p-4">
              <p className="hm-mono text-xs text-zinc-400">Validation Matrix</p>
              <p className="mt-1 text-lg font-medium text-white">
                nop=0.0: {evidence.all_nop_zero ? 'PASS' : 'FAIL'} · oracle=1.0:{' '}
                {evidence.all_oracle_one ? 'PASS' : 'FAIL'}
              </p>
              <p className="hm-mono mt-1 text-xs text-zinc-500">
                {evidence.repeat_trials}x trials · {evidence.execution_mode}
              </p>
            </div>
            <div className="rounded-xl border border-zinc-800 bg-zinc-950/70 p-4">
              <p className="hm-mono text-xs text-zinc-400">Harbor Lint</p>
              <p className="mt-1 text-lg font-medium text-white">
                {evidence.all_lint_passed ? 'All Passed' : 'Issues Found'}
              </p>
              <p className="hm-mono mt-1 text-xs text-zinc-500">
                Docker detected: {evidence.docker_available ? 'yes' : 'no'}
              </p>
            </div>
          </section>
        ) : (
          <div className="mb-10 rounded-xl border border-zinc-800 bg-zinc-950/60 p-5 text-sm text-zinc-400">
            No validation evidence file found yet. Run{' '}
            <code className="text-zinc-200">python -m harbor_pipeline validate</code> inside{' '}
            <code className="text-zinc-200">apps/harbor-pipeline</code>.
          </div>
        )}

        <section className="space-y-6">
          {tasks.map((task) => (
            <article
              key={task.slug}
              className="rounded-2xl border border-zinc-800 bg-zinc-950/80 p-6"
            >
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <span className="hm-mono inline-block rounded-full border border-zinc-700 px-2.5 py-0.5 text-xs text-zinc-300">
                    {task.evidence?.category ?? 'task'} · {task.evidence?.difficulty ?? 'medium'}
                  </span>
                  <h2 className="mt-2 text-xl font-medium text-white">{task.slug}</h2>
                  <p className="hm-mono mt-1 text-xs text-zinc-400">
                    fail_to_pass: {task.failToPass.length} tests · pass_to_pass:{' '}
                    {task.passToPassCount} regression tests
                  </p>
                </div>
                {task.evidence && (
                  <div className="hm-mono flex flex-wrap gap-2 text-xs">
                    <span className="rounded-md border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-zinc-200">
                      nop: [{task.evidence.nop_runs.map((r) => r.reward).join(', ')}]
                    </span>
                    <span className="rounded-md border border-emerald-800/70 bg-emerald-950/50 px-3 py-1.5 text-emerald-300">
                      oracle: [{task.evidence.oracle_runs.map((r) => r.reward).join(', ')}]
                    </span>
                  </div>
                )}
              </div>

              <div className="mt-5 grid gap-4 md:grid-cols-2">
                <details className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-4" open>
                  <summary className="hm-mono cursor-pointer text-xs font-medium text-zinc-200">
                    instruction.md
                  </summary>
                  <pre className="mt-3 max-h-72 overflow-auto whitespace-pre-wrap text-xs leading-relaxed text-zinc-300">
                    {task.instruction}
                  </pre>
                </details>

                <details className="rounded-lg border border-zinc-800 bg-zinc-900/50 p-4">
                  <summary className="hm-mono cursor-pointer text-xs font-medium text-zinc-200">
                    solution/solution.patch &amp; task.toml
                  </summary>
                  <pre className="mt-3 max-h-72 overflow-auto whitespace-pre text-xs leading-relaxed text-zinc-300">
                    {task.patch}
                  </pre>
                  <pre className="mt-3 max-h-48 overflow-auto whitespace-pre border-t border-zinc-800 pt-3 text-xs text-zinc-400">
                    {task.taskToml}
                  </pre>
                </details>
              </div>
            </article>
          ))}
        </section>
      </main>
      <LandingFooter />
    </div>
  );
}
