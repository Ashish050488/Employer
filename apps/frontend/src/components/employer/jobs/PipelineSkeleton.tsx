// FILE: src/components/employer/jobs/PipelineSkeleton.tsx
// Loading state for the Kanban: column-shaped shimmer blocks in the board's
// own grid, so the board does not jump from one grey card to four columns.
import { SkeletonLine } from '@/components/ui';

const SKELETON_COLUMN_COUNT = 4;
const SKELETON_CARD_COUNTS = [3, 2, 2, 1];

export default function PipelineSkeleton() {
  return (
    <div
      data-testid="pipeline-skeleton"
      aria-busy="true"
      aria-label="Loading pipeline"
      className="ui-stagger"
      style={{ display: 'grid', gridTemplateColumns: `repeat(${SKELETON_COLUMN_COUNT}, minmax(0, 1fr))`, gap: 10 }}
    >
      {SKELETON_CARD_COUNTS.map((cardCount, columnIndex) => (
        <div key={columnIndex} className="glass" style={{ borderRadius: 14, padding: 10, display: 'flex', flexDirection: 'column', gap: 8, minHeight: 240 }}>
          <SkeletonLine width="45%" height={12} style={{ marginBottom: 6 }} />
          {Array.from({ length: cardCount }, (_, cardIndex) => (
            <SkeletonLine key={cardIndex} height={58} style={{ borderRadius: 10 }} />
          ))}
        </div>
      ))}
    </div>
  );
}
