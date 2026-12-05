'use client';
// FILE: src/components/factory/runs/useRetryCountdown.ts
// Seconds left before a 429 "queue full" may be retried; ticks down to zero.
import { useEffect, useState } from 'react';

export function useRetryCountdown(): [number, (seconds: number) => void] {
  const [secondsLeft, setSecondsLeft] = useState(0);
  useEffect(() => {
    if (secondsLeft <= 0) return;
    const timeoutId = window.setTimeout(() => setSecondsLeft((seconds) => seconds - 1), 1000);
    return () => window.clearTimeout(timeoutId);
  }, [secondsLeft]);
  return [secondsLeft, setSecondsLeft];
}
