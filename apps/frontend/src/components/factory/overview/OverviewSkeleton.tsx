// FILE: src/components/factory/overview/OverviewSkeleton.tsx
// Streaming fallbacks shaped like the screens they stand in for.
import { SkeletonLine } from '@/components/ui/Skeleton';

const STAT_COUNT = 4;
const CARD_COUNT = 6;

export function OverviewSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading overview">
      <div className="fx-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
        {Array.from({ length: STAT_COUNT }, (_, index) => <SkeletonLine key={index} height={104} style={{ borderRadius: 12 }} />)}
      </div>
      <div className="fx-grid" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 360px), 1fr))', marginTop: 12 }}>
        <SkeletonLine height={240} style={{ borderRadius: 12 }} />
        <SkeletonLine height={240} style={{ borderRadius: 12 }} />
      </div>
    </div>
  );
}

export function TaskGridSkeleton() {
  return (
    <div className="fx-grid" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 300px), 1fr))' }} aria-busy="true" aria-label="Loading tasks">
      {Array.from({ length: CARD_COUNT }, (_, index) => <SkeletonLine key={index} height={168} style={{ borderRadius: 12 }} />)}
    </div>
  );
}
