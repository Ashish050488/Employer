'use client';
// FILE: src/hooks/shared/useCountUp.ts
// Counts a number up from zero to its value once, the first time `isActive`
// turns true (normally: the element scrolled into view).
//
// COMPLETE AT REST. The returned value is the target whenever no count is
// running, so server HTML, no-JavaScript and no-IntersectionObserver renders all show the real figure.
// The count only runs when the caller activates it, and never under
// prefers-reduced-motion. Decimal places follow the target (71.5 counts in
// tenths, 12 in whole numbers).

import { useEffect, useRef, useState } from 'react';

const DEFAULT_DURATION_MILLISECONDS = 900;

function easeOutCubic(progress: number): number {
  return 1 - Math.pow(1 - progress, 3);
}

function countDecimalPlaces(value: number): number {
  const text = String(value);
  const pointIndex = text.indexOf('.');
  return pointIndex === -1 ? 0 : Math.min(text.length - pointIndex - 1, 2);
}

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return true;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

export function useCountUp(
  target: number,
  isActive: boolean,
  durationMilliseconds = DEFAULT_DURATION_MILLISECONDS,
): number {
  // null = not animating, show the target as-is. A new target after the count
  // has played therefore shows straight away: re-counting from zero on every
  // data refresh would read as the number being reset.
  const [animatedValue, setAnimatedValue] = useState<number | null>(null);
  const hasPlayedRef = useRef(false);

  useEffect(() => {
    if (!isActive || hasPlayedRef.current) return;
    hasPlayedRef.current = true;
    if (prefersReducedMotion() || target === 0 || !Number.isFinite(target)) return;
    const decimalPlaces = countDecimalPlaces(target);
    const factor = Math.pow(10, decimalPlaces);
    let frameId = 0;
    let startTime: number | null = null;
    let isComplete = false;
    const step = (timestamp: number) => {
      if (startTime === null) startTime = timestamp;
      const progress = Math.min((timestamp - startTime) / durationMilliseconds, 1);
      if (progress >= 1) {
        isComplete = true;
        setAnimatedValue(null);
        return;
      }
      setAnimatedValue(Math.round(target * easeOutCubic(progress) * factor) / factor);
      frameId = requestAnimationFrame(step);
    };
    setAnimatedValue(0);
    frameId = requestAnimationFrame(step);
    return () => {
      cancelAnimationFrame(frameId);
      setAnimatedValue(null);
      // Interrupted (StrictMode's double effect, an unmount mid-count): let
      // the next activation play it again rather than skipping it.
      if (!isComplete) hasPlayedRef.current = false;
    };
  }, [isActive, target, durationMilliseconds]);

  return animatedValue ?? target;
}
