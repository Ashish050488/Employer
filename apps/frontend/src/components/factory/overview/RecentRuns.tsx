'use client';
// FILE: src/components/factory/overview/RecentRuns.tsx
// The latest five runs, kept live while any is in flight.
import Link from 'next/link';
import { CloudOff, ListChecks, Play } from 'lucide-react';
import { SkeletonLine } from '@/components/ui/Skeleton';
import { useFactoryRuns } from '../runs/useFactoryRuns';
import RunsTable from '../runs/RunsTable';
import FactoryEmptyState from '../shared/FactoryEmptyState';

const RECENT_RUN_COUNT = 5;

export default function RecentRuns() {
  const { runs, loadState, errorMessage, reload } = useFactoryRuns({ pageSize: RECENT_RUN_COUNT });
  return (
    <section className="fx-card" aria-labelledby="recent-runs-heading">
      <div className="fx-card-header">
        <h2 id="recent-runs-heading" className="fx-card-title">Recent runs</h2>
        <Link href="/factory/runs" className="fx-button fx-button--ghost fx-button--small">View all</Link>
      </div>
      {loadState === 'loading' && (
        <div className="fx-card-body" style={{ display: 'flex', flexDirection: 'column', gap: 10 }} aria-busy="true">
          {Array.from({ length: 3 }, (_, index) => <SkeletonLine key={index} height={22} />)}
        </div>
      )}
      {loadState === 'offline' && (
        <FactoryEmptyState icon={<CloudOff size={18} />} title="Factory service offline" description="Run history appears here once the service is reachable." action={<button type="button" className="fx-button fx-button--small" onClick={reload}>Retry</button>} />
      )}
      {loadState === 'error' && (
        <FactoryEmptyState icon={<CloudOff size={18} />} title="Could not load runs" description={errorMessage} action={<button type="button" className="fx-button fx-button--small" onClick={reload}>Retry</button>} />
      )}
      {loadState === 'ready' && runs.length === 0 && (
        <FactoryEmptyState icon={<ListChecks size={18} />} title="No runs yet" description="Start a run to generate or validate tasks." action={<Link href="/factory/runs/new" className="fx-button fx-button--primary fx-button--small"><Play size={13} aria-hidden /> Start run</Link>} />
      )}
      {loadState === 'ready' && runs.length > 0 && <RunsTable runs={runs} />}
    </section>
  );
}
