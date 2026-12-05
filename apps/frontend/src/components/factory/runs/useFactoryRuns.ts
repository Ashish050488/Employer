'use client';
// FILE: src/components/factory/runs/useFactoryRuns.ts
// Loads the runs list with cursor pagination, and keeps it live: while any
// visible run is queued or running it re-polls the first page.

import { useCallback, useEffect, useRef, useState } from 'react';
import { FactoryApiError, fetchFactoryRuns } from '@/api/factory-api';
import { ACTIVE_RUN_STATUSES } from '@/types/factory';
import type { FactoryRun, FactoryRunStatus } from '@/types/factory';

const LIVE_POLL_MILLISECONDS = 4000;
const IDLE_POLL_MILLISECONDS = 20000;

export type RunsLoadState = 'loading' | 'ready' | 'offline' | 'error';

export function useFactoryRuns({ pageSize, status }: { pageSize: number; status?: FactoryRunStatus | null }) {
  const [runs, setRuns] = useState<FactoryRun[]>([]);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loadState, setLoadState] = useState<RunsLoadState>('loading');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isLoadingMore, setIsLoadingMore] = useState(false);
  const hasMoreRef = useRef(false);

  const loadFirstPage = useCallback(async (signal?: AbortSignal) => {
    try {
      const page = await fetchFactoryRuns({ pageSize, status }, { signal });
      setRuns((previous) => {
        // Keep already-loaded later pages; refresh the first page in place.
        if (!hasMoreRef.current) return page.items;
        const freshIds = new Set(page.items.map((run) => run.runId));
        return [...page.items, ...previous.filter((run) => !freshIds.has(run.runId)).slice(page.items.length)];
      });
      if (!hasMoreRef.current) setNextCursor(page.nextCursor);
      setLoadState('ready');
      setErrorMessage(null);
    } catch (error) {
      if (signal?.aborted) return;
      const isOffline = error instanceof FactoryApiError && error.isOffline;
      setLoadState(isOffline ? 'offline' : 'error');
      setErrorMessage(error instanceof Error ? error.message : 'Could not load runs.');
    }
  }, [pageSize, status]);

  useEffect(() => {
    const controller = new AbortController();
    hasMoreRef.current = false;
    setLoadState('loading');
    void loadFirstPage(controller.signal);
    return () => controller.abort();
  }, [loadFirstPage]);

  const hasActiveRun = runs.some((run) => ACTIVE_RUN_STATUSES.includes(run.status));
  useEffect(() => {
    const delay = hasActiveRun ? LIVE_POLL_MILLISECONDS : IDLE_POLL_MILLISECONDS;
    const intervalId = window.setInterval(() => {
      if (document.visibilityState === 'visible') void loadFirstPage();
    }, delay);
    return () => window.clearInterval(intervalId);
  }, [hasActiveRun, loadFirstPage]);

  const loadMore = useCallback(async () => {
    if (!nextCursor || isLoadingMore) return;
    setIsLoadingMore(true);
    try {
      const page = await fetchFactoryRuns({ pageSize, status, cursor: nextCursor });
      hasMoreRef.current = true;
      setRuns((previous) => [...previous, ...page.items.filter((run) => !previous.some((existing) => existing.runId === run.runId))]);
      setNextCursor(page.nextCursor);
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'Could not load more runs.');
    } finally {
      setIsLoadingMore(false);
    }
  }, [nextCursor, isLoadingMore, pageSize, status]);

  return { runs, loadState, errorMessage, nextCursor, isLoadingMore, loadMore, reload: () => loadFirstPage() };
}
