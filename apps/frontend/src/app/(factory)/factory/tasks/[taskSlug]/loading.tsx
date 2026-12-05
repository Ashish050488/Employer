// FILE: src/app/(factory)/factory/tasks/[taskSlug]/loading.tsx
import { SkeletonLine } from '@/components/ui/Skeleton';

export default function TaskDetailLoading() {
  return (
    <div aria-busy="true" aria-label="Loading task">
      <SkeletonLine width="120px" height={20} style={{ marginBottom: 16 }} />
      <SkeletonLine width="min(420px, 80%)" height={30} style={{ marginBottom: 24 }} />
      <div className="fx-grid fx-detail-columns">
        <div className="fx-grid"><SkeletonLine height={320} style={{ borderRadius: 12 }} /><SkeletonLine height={360} style={{ borderRadius: 12 }} /></div>
        <div className="fx-grid" style={{ alignContent: 'start' }}><SkeletonLine height={240} style={{ borderRadius: 12 }} /><SkeletonLine height={200} style={{ borderRadius: 12 }} /></div>
      </div>
    </div>
  );
}
