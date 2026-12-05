'use client';
// FILE: src/components/ui/RevealOnScroll.tsx
// Fades and rises its children in the first time they scroll into view.
//
// Only elements that START below the fold are ever hidden: anything already on
// screen at mount is left alone (its own load animation, if any, covers it), so
// there is no visible-then-hidden flicker. Without JavaScript or
// IntersectionObserver the content simply renders in place.

import { useEffect, useState } from 'react';
import type { CSSProperties, ReactNode } from 'react';
import { useInView } from '@/hooks/shared/useInView';

export function RevealOnScroll({
  children, delayMilliseconds = 0, className = '', style, as: Tag = 'div',
}: {
  children: ReactNode;
  delayMilliseconds?: number;
  className?: string;
  style?: CSSProperties;
  as?: 'div' | 'section' | 'article' | 'li';
}) {
  const { ref, isInView } = useInView<HTMLElement>({ rootMargin: '0px 0px -8% 0px', threshold: 0.08 });
  const [isArmed, setIsArmed] = useState(false);

  useEffect(() => {
    const element = ref.current;
    if (!element || typeof IntersectionObserver === 'undefined') return;
    if (element.getBoundingClientRect().top > window.innerHeight) setIsArmed(true);
  }, [ref]);

  return (
    <Tag
      ref={ref as never}
      className={`ui-reveal ${className}`.trim()}
      data-armed={isArmed || undefined}
      data-revealed={isInView || undefined}
      style={{ '--reveal-delay': `${delayMilliseconds}ms`, ...style } as CSSProperties}
    >
      {children}
    </Tag>
  );
}
