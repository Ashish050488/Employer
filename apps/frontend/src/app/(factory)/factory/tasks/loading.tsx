// FILE: src/app/(factory)/factory/tasks/loading.tsx
import { SkeletonLine } from '@/components/ui/Skeleton';
import { TaskGridSkeleton } from '@/components/factory/overview/OverviewSkeleton';

export default function TasksLoading() {
  return (
    <div aria-busy="true">
      <SkeletonLine width="200px" height={30} style={{ marginBottom: 24 }} />
      <SkeletonLine width="min(380px, 100%)" height={32} style={{ marginBottom: 16 }} />
      <TaskGridSkeleton />
    </div>
  );
}
