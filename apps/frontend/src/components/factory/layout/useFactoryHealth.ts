'use client';
// FILE: src/components/factory/layout/useFactoryHealth.ts
// Polls the Task Factory /health endpoint so every screen can show whether the
// service is reachable. Pauses while the tab is hidden; re-checks on focus and
// when the browser comes back online.

import { useCallback, useEffect, useState } from 'react';
import { fetchFactoryHealth } from '@/api/factory-api';
import type { FactoryHealth } from '@/types/factory';

const POLL_INTERVAL_MILLISECONDS = 15000;
const HEALTH_TIMEOUT_MILLISECONDS = 3000;

export type FactoryConnection = 'checking' | 'online' | 'offline';

export function useFactoryHealth(): { connection: FactoryConnection; health: FactoryHealth | null; recheck: () => void } {
  const [connection, setConnection] = useState<FactoryConnection>('checking');
  const [health, setHealth] = useState<FactoryHealth | null>(null);

  const check = useCallback(async () => {
    if (typeof navigator !== 'undefined' && navigator.onLine === false) {
      setConnection('offline');
      return;
    }
    try {
      const result = await fetchFactoryHealth({ timeoutMilliseconds: HEALTH_TIMEOUT_MILLISECONDS });
      setHealth(result);
      setConnection('online');
    } catch {
      setConnection('offline');
    }
  }, []);

  useEffect(() => {
    void check();
    const intervalId = window.setInterval(() => {
      if (document.visibilityState === 'visible') void check();
    }, POLL_INTERVAL_MILLISECONDS);
    const handleWake = () => void check();
    window.addEventListener('online', handleWake);
    window.addEventListener('offline', handleWake);
    window.addEventListener('focus', handleWake);
    return () => {
      window.clearInterval(intervalId);
      window.removeEventListener('online', handleWake);
      window.removeEventListener('offline', handleWake);
      window.removeEventListener('focus', handleWake);
    };
  }, [check]);

  return { connection, health, recheck: () => void check() };
}
