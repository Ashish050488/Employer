// FILE: src/components/harbor/HarborTaskSection.tsx
// Async server component: reads every generated task folder and renders the
// run summary plus one card per task. The page wraps it in <Suspense>, so the
// hero and pipeline stream first and this fills in when the files are read.

import type { HarborEvidenceReport, HarborLoadedTask, HarborMutationReport } from './harbor-evidence-types';
import { loadHarborTasks } from './load-harbor-state';
import HarborStatTiles from './HarborStatTiles';
import type { HarborStatSummary, HarborVerdict } from './HarborStatTiles';
import HarborTaskCard from './HarborTaskCard';
import { RevealOnScroll } from '@/components/ui/RevealOnScroll';

const AGENTS_PER_TASK = 2;
const CARD_STAGGER_MILLISECONDS = 90;

function buildSummary(
  evidence: HarborEvidenceReport | null,
  tasks: HarborLoadedTask[],
  mutationReport: HarborMutationReport | null,
): HarborStatSummary {
  const categories = new Set(tasks.map((task) => task.metadata.category || task.evidence?.category).filter(Boolean));
  const trialCount = (evidence?.tasks ?? []).reduce(
    (sum, task) => sum + task.nop_runs.length + task.oracle_runs.length,
    0,
  ) || tasks.length * AGENTS_PER_TASK * (evidence?.repeat_trials ?? 0);
  const overall = mutationReport?.overall ?? null;
  return {
    taskCount: tasks.length || evidence?.total_tasks || 0,
    categoryCount: categories.size || evidence?.distinct_categories.length || 0,
    failToPassCount: tasks.reduce((sum, task) => sum + task.failToPass.length, 0),
    passToPassCount: tasks.reduce((sum, task) => sum + task.passToPassCount, 0),
    trialCount,
    mutationKillPercent: overall ? Math.round(overall.killRate * 100) : null,
    mutationKilled: overall?.killed ?? null,
    mutationTotal: overall?.total ?? null,
  };
}

function buildVerdicts(evidence: HarborEvidenceReport | null): HarborVerdict[] {
  if (!evidence) return [];
  return [
    { label: 'nop = 0.0 on every trial', isPassing: evidence.all_nop_zero },
    { label: 'oracle = 1.0 on every trial', isPassing: evidence.all_oracle_one },
    { label: 'harbor lint', isPassing: evidence.all_lint_passed },
    { label: `docker · ${evidence.execution_mode}`, isPassing: evidence.docker_available },
  ];
}

export default async function HarborTaskSection({
  evidence, mutationReport,
}: {
  evidence: HarborEvidenceReport | null;
  mutationReport: HarborMutationReport | null;
}) {
  const tasks = await loadHarborTasks(evidence, mutationReport);
  return (
    <>
      <HarborStatTiles summary={buildSummary(evidence, tasks, mutationReport)} verdicts={buildVerdicts(evidence)} />
      {!evidence && (
        <div className="mb-10 rounded-xl border border-zinc-800 bg-zinc-950/60 p-5 text-sm text-zinc-400">
          No validation evidence file found yet. Run{' '}
          <code className="text-zinc-200">python -m harbor_pipeline validate</code> inside{' '}
          <code className="text-zinc-200">apps/harbor-pipeline</code>.
        </div>
      )}
      <section aria-labelledby="harbor-tasks-heading">
        <h2 id="harbor-tasks-heading" className="hm-mono mb-6 text-xs uppercase tracking-[0.2em] text-zinc-400">
          Generated tasks
        </h2>
        <div className="flex flex-col gap-6">
          {tasks.map((task, index) => (
            <RevealOnScroll key={task.slug} delayMilliseconds={index * CARD_STAGGER_MILLISECONDS}>
              <HarborTaskCard task={task} index={index} />
            </RevealOnScroll>
          ))}
        </div>
      </section>
    </>
  );
}
