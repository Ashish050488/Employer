'use client';
// FILE: src/components/factory/runs/useRunEvents.ts
// Subscribes to a run's Server-Sent Events: `log` lines, `progress` and
// `status`. Log lines go into a ref-held buffer (not React state) and the
// component re-renders at most once per animation frame, so a burst of
// thousands of lines costs one render, not thousands.
//
// Reconnect: EventSource retries on its own and resends Last-Event-ID. When
// the browser gives up (readyState CLOSED, e.g. the service restarted) we
// reopen with backoff, passing the last seen id as ?lastEventId= so the
// server resumes rather than replaying. Terminal status closes the stream.

import { useEffect, useRef, useState } from 'react';
import { getFactoryRunEventsUrl } from '@/api/factory-api';
import type { FactoryRunProgress, FactoryRunStatus } from '@/types/factory';

export interface LogLine { text: string; level: string | null }
export type StreamState = 'connecting' | 'open' | 'reconnecting' | 'closed';

const MAXIMUM_BUFFERED_LINES = 250000;
const TRIM_LINE_COUNT = 25000;
const MAXIMUM_BACKOFF_MILLISECONDS = 15000;
const TERMINAL_STATUSES: FactoryRunStatus[] = ['succeeded', 'failed', 'cancelled'];

function parseJson(text: string): unknown {
  try { return JSON.parse(text); } catch { return null; }
}

function toLogLines(data: string): LogLine[] {
  const parsed = parseJson(data) as { line?: string; message?: string; text?: string; level?: string } | null;
  const text = parsed && typeof parsed === 'object' ? parsed.line ?? parsed.message ?? parsed.text ?? data : data;
  const level = parsed && typeof parsed === 'object' ? parsed.level ?? null : null;
  return String(text).split('\n').map((line) => ({ text: line, level }));
}

export function useRunEvents(runId: string, isEnabled: boolean) {
  const linesRef = useRef<LogLine[]>([]);
  const lastEventIdRef = useRef<string | null>(null);
  const [lineCount, setLineCount] = useState(0);
  const [droppedLineCount, setDroppedLineCount] = useState(0);
  const [progress, setProgress] = useState<FactoryRunProgress | null>(null);
  const [status, setStatus] = useState<FactoryRunStatus | null>(null);
  const [streamState, setStreamState] = useState<StreamState>('connecting');

  useEffect(() => {
    if (!isEnabled || typeof EventSource === 'undefined') return;
    let source: EventSource | null = null;
    let frameId = 0;
    let retryTimeoutId = 0;
    let attempt = 0;
    let isDisposed = false;

    const scheduleFlush = () => {
      if (frameId) return;
      frameId = requestAnimationFrame(() => {
        frameId = 0;
        const lines = linesRef.current;
        if (lines.length > MAXIMUM_BUFFERED_LINES) {
          lines.splice(0, TRIM_LINE_COUNT);
          setDroppedLineCount((count) => count + TRIM_LINE_COUNT);
        }
        setLineCount(lines.length);
      });
    };
    const remember = (event: MessageEvent) => { if (event.lastEventId) lastEventIdRef.current = event.lastEventId; };

    const connect = () => {
      source = new EventSource(getFactoryRunEventsUrl(runId, lastEventIdRef.current));
      source.onopen = () => { attempt = 0; setStreamState('open'); };
      source.addEventListener('log', (event) => {
        remember(event as MessageEvent);
        linesRef.current.push(...toLogLines((event as MessageEvent).data));
        scheduleFlush();
      });
      source.addEventListener('progress', (event) => {
        remember(event as MessageEvent);
        const parsed = parseJson((event as MessageEvent).data) as FactoryRunProgress | null;
        if (parsed && typeof parsed.completedSteps === 'number') setProgress(parsed);
      });
      source.addEventListener('status', (event) => {
        remember(event as MessageEvent);
        const data = (event as MessageEvent).data as string;
        // The service sends the full run summary; a bare status string is accepted too.
        const parsed = parseJson(data) as { status?: FactoryRunStatus; progress?: FactoryRunProgress } | null;
        const nextStatus = (parsed?.status ?? data.trim()) as FactoryRunStatus;
        setStatus(nextStatus);
        if (parsed?.progress && typeof parsed.progress.completedSteps === 'number') setProgress(parsed.progress);
        if (TERMINAL_STATUSES.includes(nextStatus)) {
          source?.close();
          setStreamState('closed');
        }
      });
      source.onerror = () => {
        if (isDisposed || !source) return;
        if (source.readyState === EventSource.CONNECTING) { setStreamState('reconnecting'); return; }
        source.close();
        setStreamState('reconnecting');
        const delay = Math.min(1000 * 2 ** attempt, MAXIMUM_BACKOFF_MILLISECONDS);
        attempt += 1;
        retryTimeoutId = window.setTimeout(connect, delay);
      };
    };

    connect();
    return () => {
      isDisposed = true;
      source?.close();
      cancelAnimationFrame(frameId);
      window.clearTimeout(retryTimeoutId);
    };
  }, [runId, isEnabled]);

  return { linesRef, lineCount, droppedLineCount, progress, status, streamState };
}
