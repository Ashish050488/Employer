'use client';
// FILE: src/components/factory/runs/RunsTable.tsx
// Runs as a dense table: status, kind, progress, duration, age. Rows link to
// the live console. Collapses to stacked rows on narrow screens via CSS.
import Link from 'next/link';
import { memo } from 'react';
import type { FactoryRun } from '@/types/factory';
import RunStatusBadge from '../shared/RunStatusBadge';
import { formatDuration, formatTimeAgo } from '../shared/factory-format';

const RunRow = memo(function RunRow({ run }: { run: FactoryRun }) {
  const progress = run.progress;
  const fraction = progress && progress.totalSteps > 0 ? progress.completedSteps / progress.totalSteps : null;
  return (
    <tr>
      <td><Link href={`/factory/runs/${encodeURIComponent(run.runId)}`} className="fx-row-link fx-mono">{run.runId.slice(0, 8)}</Link></td>
      <td><span className="fx-badge">{run.kind}</span></td>
      <td><RunStatusBadge status={run.status} /></td>
      <td style={{ minWidth: 140 }}>
        {fraction == null ? <span className="fx-faint">—</span> : (
          <span style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <span className="fx-progress" style={{ flex: 1 }} aria-hidden>
              <span className="fx-progress-fill" data-status={run.status} style={{ display: 'block', transform: `scaleX(${fraction})` }} />
            </span>
            <span className="fx-mono fx-muted" style={{ fontSize: 11 }}>{progress!.completedSteps}/{progress!.totalSteps}</span>
          </span>
        )}
      </td>
      <td className="fx-mono fx-muted">{formatDuration(run.durationMs)}</td>
      <td className="fx-muted">{formatTimeAgo(run.createdAt ?? run.startedAt)}</td>
    </tr>
  );
});

export default function RunsTable({ runs }: { runs: FactoryRun[] }) {
  return (
    <div style={{ overflowX: 'auto' }}>
      <table className="fx-table">
        <thead>
          <tr><th scope="col">Run</th><th scope="col">Kind</th><th scope="col">Status</th><th scope="col">Progress</th><th scope="col">Duration</th><th scope="col">Started</th></tr>
        </thead>
        <tbody>{runs.map((run) => <RunRow key={run.runId} run={run} />)}</tbody>
      </table>
    </div>
  );
}
