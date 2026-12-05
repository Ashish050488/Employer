// FILE: src/lib/factory/factory-data.ts
// Server-side data access for the /factory pages: ask the live service first
// (short timeout, so an offline service never stalls a render), and fall back
// to the on-disk snapshot. Each result says which source it came from so the
// page can show an honest "offline — showing snapshot" banner.

import {
  FactoryApiError, fetchFactoryEvidenceSummary, fetchFactoryHealth, fetchFactoryTask, fetchFactoryTaskFile,
  fetchFactoryTasks,
} from '@/api/factory-api';
import type { CursorPage } from '@/api/factory-api';
import type {
  FactoryEvidenceSummary, FactoryFileKind, FactoryHealth, FactorySourced, FactoryTaskDetail, FactoryTaskSummary,
} from '@/types/factory';
import {
  loadSnapshotEvidenceSummary, loadSnapshotTask, loadSnapshotTaskFile, loadSnapshotTasks,
} from './factory-snapshot';

const SERVER_TIMEOUT_MILLISECONDS = 1500;
const OPTIONS = { timeoutMilliseconds: SERVER_TIMEOUT_MILLISECONDS };
export const TASK_PAGE_SIZE = 24;

function isNotFound(error: unknown): boolean {
  return error instanceof FactoryApiError && error.status === 404;
}

export async function getFactoryHealth(): Promise<FactoryHealth | null> {
  try {
    return await fetchFactoryHealth(OPTIONS);
  } catch {
    return null;
  }
}

export async function getEvidenceSummary(): Promise<FactorySourced<FactoryEvidenceSummary | null>> {
  try {
    return { data: await fetchFactoryEvidenceSummary(OPTIONS), source: 'live' };
  } catch {
    return { data: await loadSnapshotEvidenceSummary(), source: 'snapshot' };
  }
}

function matchesFilters(task: FactoryTaskSummary, category: string | null, search: string | null): boolean {
  if (category && task.category !== category) return false;
  if (!search) return true;
  const needle = search.toLowerCase();
  return [task.taskSlug, task.title, task.description, task.category].some((field) => field?.toLowerCase().includes(needle));
}

export async function getTaskPage(
  filters: { category: string | null; search: string | null },
): Promise<FactorySourced<CursorPage<FactoryTaskSummary>>> {
  try {
    return { data: await fetchFactoryTasks({ ...filters, pageSize: TASK_PAGE_SIZE }, OPTIONS), source: 'live' };
  } catch {
    const items = (await loadSnapshotTasks()).filter((task) => matchesFilters(task, filters.category, filters.search));
    return { data: { items, nextCursor: null, total: items.length }, source: 'snapshot' };
  }
}

/** Categories for the filter bar. Snapshot is cheap and always complete. */
export async function getTaskCategories(): Promise<string[]> {
  const tasks = await loadSnapshotTasks();
  return [...new Set(tasks.map((task) => task.category))].sort();
}

export async function getTaskDetail(taskSlug: string): Promise<FactorySourced<FactoryTaskDetail> | null> {
  try {
    return { data: await fetchFactoryTask(taskSlug, OPTIONS), source: 'live' };
  } catch (error) {
    const snapshot = await loadSnapshotTask(taskSlug);
    if (snapshot) return { data: snapshot, source: 'snapshot' };
    if (isNotFound(error)) return null;
    return null;
  }
}

export async function getTaskFile(
  taskSlug: string, fileKind: FactoryFileKind, source: FactorySourced<unknown>['source'],
): Promise<string | null> {
  if (source === 'live') {
    try {
      return await fetchFactoryTaskFile(taskSlug, fileKind, OPTIONS);
    } catch { /* fall through to disk */ }
  }
  return loadSnapshotTaskFile(taskSlug, fileKind);
}
