'use client';
// FILE: src/hooks/shared/useInView.ts
// The ONE reveal-on-scroll hook. Every component that needs to know whether it
// has scrolled into view reads it from here rather than wiring its own
// IntersectionObserver.
//
// `once` (the default) disconnects after the first intersection: a reveal
// should play one time, not every time the element scrolls past.
//
// Where IntersectionObserver does not exist (old browsers, some test DOMs) the
// hook reports `isInView: false` and `isSupported: false`, and callers keep
// their final, readable state rather than waiting on an observer that will
// never fire.

import { useEffect, useRef, useState } from 'react';
import type { RefObject } from 'react';

interface InViewOptions {
  /** Stop observing after the first time the element enters. @default true */
  once?: boolean;
  /** Margin around the viewport, as in IntersectionObserver. @default '0px 0px -10% 0px' */
  rootMargin?: string;
  /** Fraction of the element that must be visible. @default 0.15 */
  threshold?: number;
}

export interface InViewState<TElement extends Element> {
  ref: RefObject<TElement | null>;
  isInView: boolean;
  isSupported: boolean;
}

export function useInView<TElement extends Element = HTMLDivElement>({
  once = true,
  rootMargin = '0px 0px -10% 0px',
  threshold = 0.15,
}: InViewOptions = {}): InViewState<TElement> {
  const ref = useRef<TElement | null>(null);
  const [isInView, setIsInView] = useState(false);
  const [isSupported, setIsSupported] = useState(false);

  useEffect(() => {
    const element = ref.current;
    if (!element || typeof IntersectionObserver === 'undefined') return;
    setIsSupported(true);
    const observer = new IntersectionObserver(
      (entries) => {
        const isIntersecting = entries.some((entry) => entry.isIntersecting);
        if (isIntersecting) {
          setIsInView(true);
          if (once) observer.disconnect();
        } else if (!once) {
          setIsInView(false);
        }
      },
      { rootMargin, threshold },
    );
    observer.observe(element);
    return () => observer.disconnect();
  }, [once, rootMargin, threshold]);

  return { ref, isInView, isSupported };
}
