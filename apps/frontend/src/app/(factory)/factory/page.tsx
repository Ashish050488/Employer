// FILE: src/app/(factory)/factory/page.tsx
// Task Factory overview: evidence health, validation checks, categories,
// recent runs and the latest tasks. Evidence streams in behind a skeleton.
import Link from 'next/link';
import { Suspense } from 'react';
import { ArrowRight, Play } from 'lucide-react';
import FactoryPageHeader from '@/components/factory/shared/FactoryPageHeader';
import SnapshotBanner from '@/components/factory/shared/SnapshotBanner';
import OverviewStats from '@/components/factory/overview/OverviewStats';
import ValidationMatrix from '@/components/factory/overview/ValidationMatrix';
import CategoryBreakdown from '@/components/factory/overview/CategoryBreakdown';
import RecentRuns from '@/components/factory/overview/RecentRuns';
import TaskCard from '@/components/factory/tasks/TaskCard';
import { OverviewSkeleton } from '@/components/factory/overview/OverviewSkeleton';
import { getEvidenceSummary, getTaskPage } from '@/lib/factory/factory-data';
import { shortCommit } from '@/components/factory/shared/factory-format';

export const dynamic = 'force-dynamic';
export const metadata = { title: 'Overview' };

const LATEST_TASK_COUNT = 6;

async function OverviewContent() {
  const [evidence, taskPage] = await Promise.all([getEvidenceSummary(), getTaskPage({ category: null, search: null })]);
  const summary = evidence.data;
  const tasks = taskPage.data.items;
  const source = evidence.source === 'live' && taskPage.source === 'live' ? 'live' : 'snapshot';
  return (
    <>
      <SnapshotBanner source={source} />
      {summary?.foundationRepository && (
        <p className="fx-muted fx-mono" style={{ margin: '-12px 0 20px', fontSize: 'var(--fx-text-sm)' }}>
          {summary.foundationRepository} @ {shortCommit(summary.baseCommit)}
        </p>
      )}
      <OverviewStats
        summary={summary}
        taskCount={Math.max(tasks.length, summary?.totalTasks ?? 0)}
        categories={[...new Set([...(summary?.categories ?? []), ...tasks.map((task) => task.category)])]}
      />
      <div className="fx-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 360px), 1fr))', marginTop: 12 }}>
        <ValidationMatrix summary={summary} />
        <CategoryBreakdown tasks={tasks} />
      </div>
      <div style={{ marginTop: 12 }}><RecentRuns /></div>
      <section aria-labelledby="latest-tasks-heading" style={{ marginTop: 28 }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
          <h2 id="latest-tasks-heading" className="fx-card-title">Tasks</h2>
          <Link href="/factory/tasks" className="fx-button fx-button--ghost fx-button--small m-nudge">Browse catalog <ArrowRight size={13} className="m-nudge__icon" aria-hidden /></Link>
        </div>
        <div className="fx-grid ui-stagger" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 300px), 1fr))' }}>
          {tasks.slice(0, LATEST_TASK_COUNT).map((task) => <TaskCard key={task.taskSlug} task={task} />)}
        </div>
      </section>
    </>
  );
}

export default function FactoryOverviewPage() {
  return (
    <>
      <FactoryPageHeader
        eyebrow="Task Factory"
        title="Overview"
        subtitle="Harbor coding tasks generated from a pinned repository, each proven by a nop agent scoring 0.0 and the oracle patch scoring 1.0."
        actions={<Link href="/factory/runs/new" className="fx-button fx-button--primary"><Play size={14} aria-hidden /> Start run</Link>}
      />
      <Suspense fallback={<OverviewSkeleton />}>
        <OverviewContent />
      </Suspense>
    </>
  );
}
