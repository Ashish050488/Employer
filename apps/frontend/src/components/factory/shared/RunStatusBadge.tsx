// FILE: src/components/factory/shared/RunStatusBadge.tsx
// A run's status as a coloured badge; active runs get a pulsing dot.
import type { FactoryRunStatus } from '@/types/factory';

const TONE_BY_STATUS: Record<FactoryRunStatus, string | undefined> = {
  queued: undefined, running: 'accent', succeeded: 'success', failed: 'danger', cancelled: 'warning',
};
const LABEL_BY_STATUS: Record<FactoryRunStatus, string> = {
  queued: 'Queued', running: 'Running', succeeded: 'Succeeded', failed: 'Failed', cancelled: 'Cancelled',
};

export default function RunStatusBadge({ status }: { status: FactoryRunStatus }) {
  return (
    <span className="fx-badge" data-tone={TONE_BY_STATUS[status]}>
      <span className="fx-dot" data-live={status === 'running' || undefined} aria-hidden />
      {LABEL_BY_STATUS[status] ?? status}
    </span>
  );
}
