'use client';
// FILE: src/components/factory/runs/RunConsole.tsx
// Live run console: status, progress bar with the current step, elapsed time,
// cancel (confirmed), stream connection state, and the virtualized log.

import Link from 'next/link';
import { useEffect, useState } from 'react';
import { ArrowLeft, CloudOff, SearchX, Square, Wifi, WifiOff } from 'lucide-react';
import { cancelFactoryRun, FactoryApiError } from '@/api/factory-api';
import { Modal } from '@/components/ui/Modal';
import { useToast } from '@/components/ui/Toast';
import { SkeletonLine } from '@/components/ui/Skeleton';
import { ACTIVE_RUN_STATUSES } from '@/types/factory';
import RunStatusBadge from '../shared/RunStatusBadge';
import FactoryEmptyState from '../shared/FactoryEmptyState';
import { formatDuration } from '../shared/factory-format';
import VirtualizedLog from './VirtualizedLog';
import { useRunEvents } from './useRunEvents';
import { useRunSnapshot } from './useRunSnapshot';
import { useFactoryToken } from './useFactoryToken';

const STREAM_LABEL = { connecting: 'Connecting…', open: 'Live', reconnecting: 'Reconnecting…', closed: 'Stream ended' } as const;

function useElapsedMilliseconds(startedAt: string | null | undefined, isRunning: boolean): number | null {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!isRunning) return;
    const intervalId = window.setInterval(() => setNow(Date.now()), 1000);
    return () => window.clearInterval(intervalId);
  }, [isRunning]);
  if (!startedAt) return null;
  return now - new Date(startedAt).getTime();
}

export default function RunConsole({ runId }: { runId: string }) {
  const { showToast } = useToast();
  const [token] = useFactoryToken();
  const { run, setRun, state, reload } = useRunSnapshot(runId);
  const events = useRunEvents(runId, state === 'ready');
  const [isConfirmingCancel, setIsConfirmingCancel] = useState(false);
  const [isCancelling, setIsCancelling] = useState(false);

  const status = events.status ?? run?.status ?? 'queued';
  const progress = events.progress ?? run?.progress ?? null;
  const isActive = ACTIVE_RUN_STATUSES.includes(status);
  const elapsed = useElapsedMilliseconds(run?.startedAt ?? run?.createdAt, isActive);
  const fraction = progress && progress.totalSteps > 0 ? progress.completedSteps / progress.totalSteps : null;

  useEffect(() => { if (events.status && !ACTIVE_RUN_STATUSES.includes(events.status)) void reload(); }, [events.status, reload]);

  const handleCancel = async () => {
    setIsCancelling(true);
    try {
      setRun(await cancelFactoryRun(runId, token || null));
      showToast('info', 'Run cancelled');
      setIsConfirmingCancel(false);
    } catch (error) {
      showToast('error', error instanceof FactoryApiError && (error.status === 401 || error.status === 403)
        ? 'Cancel needs a valid API token (set it on the New run form).'
        : error instanceof Error ? error.message : 'Could not cancel the run.');
    } finally {
      setIsCancelling(false);
    }
  };

  const back = (
    <Link href="/factory/runs" className="fx-button fx-button--ghost fx-button--small m-nudge m-nudge--back" style={{ marginBottom: 12, marginLeft: -8 }}>
      <ArrowLeft size={13} className="m-nudge__icon" aria-hidden /> Runs
    </Link>
  );
  if (state === 'loading') return <>{back}<SkeletonLine width="280px" height={28} style={{ marginBottom: 20 }} /><SkeletonLine height={420} style={{ borderRadius: 12 }} /></>;
  if (state !== 'ready' || !run) {
    return (
      <>{back}
        <div className="fx-card">
          {state === 'not-found'
            ? <FactoryEmptyState icon={<SearchX size={18} />} title="Run not found" description={`No run with id ${runId}.`} />
            : <FactoryEmptyState icon={<CloudOff size={18} />} title={state === 'offline' ? 'Factory service offline' : 'Could not load the run'} description="The console reconnects once the service is reachable." action={<button type="button" className="fx-button fx-button--small" onClick={() => void reload()}>Retry</button>} />}
        </div>
      </>
    );
  }

  return (
    <>
      {back}
      <header className="fx-page-header ui-rise">
        <div style={{ minWidth: 0 }}>
          <div className="fx-eyebrow">{run.kind} run</div>
          <h1 className="fx-page-title fx-mono" style={{ fontSize: 22, overflowWrap: 'anywhere' }}>{run.runId}</h1>
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, marginTop: 8 }}>
            <RunStatusBadge status={status} />
            <span className="fx-badge" title="Event stream">{events.streamState === 'open' ? <Wifi size={11} aria-hidden /> : <WifiOff size={11} aria-hidden />}{STREAM_LABEL[events.streamState]}</span>
            <span className="fx-muted fx-mono" style={{ fontSize: 'var(--fx-text-sm)' }}>{formatDuration(isActive ? elapsed : run.durationMs ?? elapsed)}</span>
          </div>
        </div>
        {isActive && (
          <button type="button" className="fx-button fx-button--danger" onClick={() => setIsConfirmingCancel(true)}>
            <Square size={13} aria-hidden /> Cancel run
          </button>
        )}
      </header>

      <section className="fx-card" aria-label="Run progress" style={{ marginBottom: 12 }}>
        <div className="fx-card-body" style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, fontSize: 'var(--fx-text-sm)' }}>
            <span className="fx-muted" aria-live="polite">{progress?.currentStep ?? (isActive ? 'Waiting for the first step…' : 'Finished')}</span>
            <span className="fx-mono">{progress ? `${progress.completedSteps} / ${progress.totalSteps}` : '—'}</span>
          </div>
          <div className="fx-progress" role="progressbar" aria-valuemin={0} aria-valuemax={progress?.totalSteps ?? 100} aria-valuenow={progress?.completedSteps ?? undefined} aria-label="Run progress">
            <span className="fx-progress-fill" data-status={status} data-indeterminate={fraction == null && isActive ? '' : undefined} style={{ display: 'block', transform: fraction == null ? undefined : `scaleX(${fraction})` }} />
          </div>
          {run.errorMessage && <p className="fx-error-text" style={{ margin: 0 }}>{run.errorMessage}</p>}
        </div>
      </section>

      <section className="fx-card" aria-labelledby="log-heading">
        <div className="fx-card-header">
          <h2 id="log-heading" className="fx-card-title">Log</h2>
          <span className="fx-faint fx-mono" style={{ fontSize: 11 }}>
            {events.lineCount.toLocaleString()} lines{events.droppedLineCount > 0 ? ` (oldest ${events.droppedLineCount.toLocaleString()} trimmed)` : ''}
          </span>
        </div>
        <VirtualizedLog linesRef={events.linesRef} lineCount={events.lineCount} firstLineNumber={events.droppedLineCount + 1} emptyMessage={isActive ? 'Waiting for output…' : 'No log output was recorded.'} />
      </section>

      <Modal isOpen={isConfirmingCancel} onClose={() => setIsConfirmingCancel(false)} title="Cancel this run?" size="sm" footer={<>
        <button type="button" className="fx-button" onClick={() => setIsConfirmingCancel(false)}>Keep running</button>
        <button type="button" className="fx-button fx-button--danger" onClick={() => void handleCancel()} disabled={isCancelling}>{isCancelling ? 'Cancelling…' : 'Cancel run'}</button>
      </>}>
        Work in progress stops. Tasks already written stay on disk.
      </Modal>
    </>
  );
}
