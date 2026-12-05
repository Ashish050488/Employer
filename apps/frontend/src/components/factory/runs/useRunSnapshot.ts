'use client';
// FILE: src/components/factory/runs/useRunSnapshot.ts
// The run record itself (GET /runs/{id}), re-polled while the run is active as
// a backstop for the event stream.
import { useCallback, useEffect, useState } from 'react';
import { FactoryApiError, fetchFactoryRun } from '@/api/factory-api';
import { ACTIVE_RUN_STATUSES } from '@/types/factory';
import type { FactoryRun } from '@/types/factory';

const ACTIVE_POLL_MILLISECONDS = 5000;

export type RunSnapshotState = 'loading' | 'ready' | 'offline' | 'not-found' | 'error';

export function useRunSnapshot(runId: string) {
  const [run, setRun] = useState<FactoryRun | null>(null);
  const [state, setState] = useState<RunSnapshotState>('loading');

  const load = useCallback(async () => {
    try {
      setRun(await fetchFactoryRun(runId));
      setState('ready');
    } catch (error) {
      if (error instanceof FactoryApiError && error.status === 404) setState('not-found');
      else if (error instanceof FactoryApiError && error.isOffline) setState('offline');
      else setState('error');
    }
  }, [runId]);

  useEffect(() => { void load(); }, [load]);

  const isActive = !run || ACTIVE_RUN_STATUSES.includes(run.status);
  useEffect(() => {
    if (!isActive) return;
    const intervalId = window.setInterval(() => { if (document.visibilityState === 'visible') void load(); }, ACTIVE_POLL_MILLISECONDS);
    return () => window.clearInterval(intervalId);
  }, [isActive, load]);

  return { run, setRun, state, reload: load };
}
