'use client';
// FILE: src/components/factory/runs/RunsBrowser.tsx
// Runs list screen body: status filter, live-updating table, load-more, and
// the loading / offline / error / empty states.
import Link from 'next/link';
import { useState } from 'react';
import { CloudOff, ListChecks, Play } from 'lucide-react';
import { SkeletonLine } from '@/components/ui/Skeleton';
import { Spinner } from '@/components/ui/Spinner';
import type { FactoryRunStatus } from '@/types/factory';
import { useFactoryRuns } from './useFactoryRuns';
import RunsTable from './RunsTable';
import FactoryEmptyState from '../shared/FactoryEmptyState';

const PAGE_SIZE = 25;
const STATUS_FILTERS: Array<{ value: FactoryRunStatus | null; label: string }> = [
  { value: null, label: 'All' }, { value: 'running', label: 'Running' }, { value: 'queued', label: 'Queued' },
  { value: 'succeeded', label: 'Succeeded' }, { value: 'failed', label: 'Failed' }, { value: 'cancelled', label: 'Cancelled' },
];

export default function RunsBrowser() {
  const [status, setStatus] = useState<FactoryRunStatus | null>(null);
  const { runs, loadState, errorMessage, nextCursor, isLoadingMore, loadMore, reload } = useFactoryRuns({ pageSize: PAGE_SIZE, status });
  return (
    <>
      <div className="fx-segmented" role="radiogroup" aria-label="Filter by status" style={{ marginBottom: 14 }}>
        {STATUS_FILTERS.map((filter) => (
          <button key={filter.label} type="button" role="radio" aria-checked={status === filter.value} className="fx-segment" onClick={() => setStatus(filter.value)}>
            {filter.label}
          </button>
        ))}
      </div>
      <section className="fx-card" aria-label="Runs" aria-busy={loadState === 'loading'}>
        {loadState === 'loading' && (
          <div className="fx-card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {Array.from({ length: 6 }, (_, index) => <SkeletonLine key={index} height={24} />)}
          </div>
        )}
        {(loadState === 'offline' || loadState === 'error') && (
          <FactoryEmptyState
            icon={<CloudOff size={18} />}
            title={loadState === 'offline' ? 'Factory service offline' : 'Could not load runs'}
            description={loadState === 'offline' ? 'Runs are listed here once the Task Factory service is reachable. It retries automatically.' : errorMessage}
            action={<button type="button" className="fx-button fx-button--small" onClick={reload}>Retry now</button>}
          />
        )}
        {loadState === 'ready' && runs.length === 0 && (
          <FactoryEmptyState
            icon={<ListChecks size={18} />}
            title={status ? `No ${status} runs` : 'No runs yet'}
            description="Runs generate, validate or mutation-test tasks. Their logs stream live."
            action={<Link href="/factory/runs/new" className="fx-button fx-button--primary fx-button--small"><Play size={13} aria-hidden /> Start run</Link>}
          />
        )}
        {loadState === 'ready' && runs.length > 0 && <RunsTable runs={runs} />}
      </section>
      {loadState === 'ready' && nextCursor && (
        <div style={{ display: 'flex', justifyContent: 'center', marginTop: 16 }}>
          <button type="button" className="fx-button fx-button--small" onClick={() => void loadMore()} disabled={isLoadingMore}>
            {isLoadingMore ? <Spinner size={13} /> : null} Load more
          </button>
        </div>
      )}
    </>
  );
}
