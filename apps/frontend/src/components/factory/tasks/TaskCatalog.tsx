'use client';
// FILE: src/components/factory/tasks/TaskCatalog.tsx
// The task grid with infinite scroll: the server renders the first page, and
// when the sentinel below the grid scrolls into view the next cursor page is
// fetched from the service. A "Load more" button is the keyboard and
// no-IntersectionObserver fallback.

import { useEffect, useState } from 'react';
import { Boxes, SearchX } from 'lucide-react';
import { fetchFactoryTasks } from '@/api/factory-api';
import { useInView } from '@/hooks/shared/useInView';
import { Spinner } from '@/components/ui/Spinner';
import type { FactoryDataSource, FactoryTaskSummary } from '@/types/factory';
import TaskCard from './TaskCard';
import FactoryEmptyState from '../shared/FactoryEmptyState';

const PAGE_SIZE = 24;

export default function TaskCatalog({
  initialTasks, initialCursor, total, source, category, search,
}: {
  initialTasks: FactoryTaskSummary[];
  initialCursor: string | null;
  total: number | null;
  source: FactoryDataSource;
  category: string | null;
  search: string | null;
}) {
  const [tasks, setTasks] = useState(initialTasks);
  const [cursor, setCursor] = useState(initialCursor);
  const [isLoading, setIsLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const { ref: sentinelRef, isInView } = useInView<HTMLDivElement>({ once: false, rootMargin: '0px 0px 400px 0px', threshold: 0 });

  // A new server render (filters changed) replaces the list.
  useEffect(() => { setTasks(initialTasks); setCursor(initialCursor); setLoadError(null); }, [initialTasks, initialCursor]);

  const loadMore = async () => {
    if (!cursor || isLoading || source !== 'live') return;
    setIsLoading(true);
    setLoadError(null);
    try {
      const page = await fetchFactoryTasks({ cursor, pageSize: PAGE_SIZE, category, search });
      setTasks((previous) => [...previous, ...page.items.filter((item) => !previous.some((task) => task.taskSlug === item.taskSlug))]);
      setCursor(page.nextCursor);
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : 'Could not load more tasks.');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    if (isInView && !loadError) void loadMore();
    // loadMore reads the latest state; the sentinel entering view is the trigger.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [isInView, cursor]);

  if (tasks.length === 0) {
    return search || category
      ? <FactoryEmptyState icon={<SearchX size={18} />} title="No matching tasks" description="Try a different search or clear the category filter." />
      : <FactoryEmptyState icon={<Boxes size={18} />} title="No tasks yet" description="Start a generate run to create the first tasks." />;
  }

  return (
    <>
      <p className="fx-faint" style={{ margin: '0 0 10px', fontSize: 'var(--fx-text-sm)' }} aria-live="polite">
        Showing {tasks.length}{total != null ? ` of ${total}` : ''} tasks
      </p>
      <div className="fx-grid ui-stagger" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(min(100%, 300px), 1fr))' }}>
        {tasks.map((task) => <TaskCard key={task.taskSlug} task={task} />)}
      </div>
      <div ref={sentinelRef} style={{ display: 'flex', justifyContent: 'center', padding: 20, minHeight: 1 }}>
        {isLoading && <Spinner size={16} />}
        {!isLoading && cursor && source === 'live' && (
          <button type="button" className="fx-button fx-button--small" onClick={() => void loadMore()}>
            {loadError ? 'Retry loading' : 'Load more'}
          </button>
        )}
      </div>
      {loadError && <p className="fx-error-text" role="alert" style={{ textAlign: 'center' }}>{loadError}</p>}
    </>
  );
}
