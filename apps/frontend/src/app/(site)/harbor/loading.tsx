// FILE: src/app/(site)/harbor/loading.tsx
// Route-level fallback while the evidence report is read.
import HarborTaskSkeleton from '@/components/harbor/HarborTaskSkeleton';

export default function HarborLoading() {
  return (
    <div className="hm-root min-h-screen bg-[#09090B]">
      <main className="mx-auto w-full max-w-6xl px-6 pt-32 pb-24">
        <div className="m-skeleton harbor-skeleton mb-6 h-6 w-64" />
        <div className="m-skeleton harbor-skeleton mb-14 h-28 max-w-3xl" />
        <HarborTaskSkeleton />
      </main>
    </div>
  );
}
