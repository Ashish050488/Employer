// FILE: src/components/ui/Skeleton.tsx
// Loading placeholders. SkeletonLine for single bars, SkeletonCard for a
// card-shaped cluster. Both use the composited `.m-skeleton` shimmer from
// motion.css: a highlight that slides across on `transform`, so the shimmer
// never repaints the block itself.
import type { CSSProperties } from 'react';
import { RADIUS } from '../../theme/tokens';

const SHIMMER: CSSProperties = { borderRadius: RADIUS.xs };

export function SkeletonLine({
  width = '100%', height = 14, style,
}: {
  width?: string;
  height?: number;
  style?: CSSProperties;
}) {
  return <div aria-hidden className="m-skeleton" style={{ ...SHIMMER, width, height, ...style }} />;
}

export function SkeletonCard({
  lines = 3, style,
}: {
  lines?: number;
  style?: CSSProperties;
}) {
  return (
    <div
      aria-hidden
      className="ui-fade"
      style={{
        padding: 16, borderRadius: RADIUS.lg,
        border: '1px solid var(--border)', background: 'var(--surface)',
        display: 'flex', flexDirection: 'column', gap: 12, ...style,
      }}
    >
      <SkeletonLine width="40%" height={18} />
      {Array.from({ length: lines }).map((_, i) => (
        <SkeletonLine key={i} width={i === lines - 1 ? '70%' : '100%'} />
      ))}
    </div>
  );
}
