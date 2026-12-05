// FILE: src/app/(factory)/factory/tasks/page.tsx
// Task catalog: filters in the URL, first page rendered on the server and
// streamed behind a skeleton, further pages fetched as the reader scrolls.
import { Suspense } from 'react';
import FactoryPageHeader from '@/components/factory/shared/FactoryPageHeader';
import SnapshotBanner from '@/components/factory/shared/SnapshotBanner';
import TaskFilters from '@/components/factory/tasks/TaskFilters';
import TaskCatalog from '@/components/factory/tasks/TaskCatalog';
import { TaskGridSkeleton } from '@/components/factory/overview/OverviewSkeleton';
import { getTaskCategories, getTaskPage } from '@/lib/factory/factory-data';

export const dynamic = 'force-dynamic';
export const metadata = { title: 'Tasks' };

type SearchParams = Promise<{ category?: string; search?: string }>;

async function CatalogResults({ category, search }: { category: string | null; search: string | null }) {
  const page = await getTaskPage({ category, search });
  return (
    <>
      <SnapshotBanner source={page.source} />
      <TaskCatalog
        initialTasks={page.data.items}
        initialCursor={page.data.nextCursor}
        total={page.data.total}
        source={page.source}
        category={category}
        search={search}
      />
    </>
  );
}

export default async function FactoryTasksPage({ searchParams }: { searchParams: SearchParams }) {
  const parameters = await searchParams;
  const category = parameters.category?.trim() || null;
  const search = parameters.search?.trim() || null;
  const categories = await getTaskCategories();
  return (
    <>
      <FactoryPageHeader eyebrow="Catalog" title="Tasks" subtitle="Every generated task with its category, generator and latest validation rewards." />
      <TaskFilters categories={categories} />
      <Suspense key={`${category}-${search}`} fallback={<TaskGridSkeleton />}>
        <CatalogResults category={category} search={search} />
      </Suspense>
    </>
  );
}
