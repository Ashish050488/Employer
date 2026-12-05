'use client';
// FILE: src/components/ui/CountUpNumber.tsx
// A figure that counts up from zero the first time it scrolls into view.
// null / NaN render the "—" placeholder and never animate. Tabular numerals
// keep the width steady while the digits change, so nothing beside it jitters.

import type { CSSProperties } from 'react';
import { useInView } from '@/hooks/shared/useInView';
import { useCountUp } from '@/hooks/shared/useCountUp';

const EMPTY_PLACEHOLDER = '—';

export function CountUpNumber({
  value, suffix = '', durationMilliseconds, className, style,
}: {
  value: number | null;
  suffix?: string;
  durationMilliseconds?: number;
  className?: string;
  style?: CSSProperties;
}) {
  const isNumber = value != null && !Number.isNaN(value);
  const { ref, isInView } = useInView<HTMLSpanElement>();
  const displayValue = useCountUp(isNumber ? value : 0, isNumber && isInView, durationMilliseconds);
  return (
    <span ref={ref} className={className} style={{ fontVariantNumeric: 'tabular-nums', ...style }}>
      {isNumber ? `${displayValue}${suffix}` : EMPTY_PLACEHOLDER}
    </span>
  );
}
