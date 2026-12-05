// FILE: src/components/harbor/HarborTaskSkeleton.tsx
// Streaming fallback for the task section: tile and card shapes with the
// shared composited shimmer, so the layout does not jump when data lands.

const TILE_COUNT = 5;
const CARD_COUNT = 3;

export default function HarborTaskSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading generated tasks">
      <div className="mb-12 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {Array.from({ length: TILE_COUNT }, (_, index) => (
          <div key={index} className="m-skeleton harbor-skeleton h-[104px]" />
        ))}
      </div>
      <div className="flex flex-col gap-6">
        {Array.from({ length: CARD_COUNT }, (_, index) => (
          <div key={index} className="m-skeleton harbor-skeleton h-[320px]" />
        ))}
      </div>
    </div>
  );
}
