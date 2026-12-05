// FILE: src/api/factory-api.ts
// Typed client for the Task Factory service. Works in the browser and on the
// server (plain fetch). Every call unwraps the { data, meta, error } envelope
// and throws FactoryApiError on failure, carrying the HTTP status and, for a
// 429, the Retry-After seconds, so callers can explain exactly what happened.
// Reads go straight to the service. Writes (start / cancel) go to this app's
// own /api/factory route handlers, which add the bearer token on the server;
// no token is ever held or shipped in the browser.

import type {
  FactoryCreateRunRequest, FactoryEnvelope, FactoryEvidenceSummary, FactoryFileKind, FactoryHealth,
  FactoryMeta, FactoryRun, FactoryRunStatus, FactoryTaskDetail, FactoryTaskSummary,
} from '@/types/factory';

const DEFAULT_FACTORY_API_URL = 'http://localhost:8000';
/** Same-origin route handlers that proxy write calls (see src/app/api/factory/). */
const FACTORY_WRITE_BASE_PATH = '/api/factory';

export function getFactoryApiBaseUrl(): string {
  return (process.env.NEXT_PUBLIC_FACTORY_API_URL || DEFAULT_FACTORY_API_URL).replace(/\/$/, '');
}

export class FactoryApiError extends Error {
  /** 0 = the service could not be reached at all (offline, CORS, timeout). */
  readonly status: number;
  readonly code?: string;
  readonly retryAfterSeconds?: number;
  constructor(message: string, status: number, code?: string, retryAfterSeconds?: number) {
    super(message);
    this.name = 'FactoryApiError';
    this.status = status;
    this.code = code;
    this.retryAfterSeconds = retryAfterSeconds;
  }
  get isOffline(): boolean { return this.status === 0; }
}

interface RequestOptions {
  method?: 'GET' | 'POST';
  body?: unknown;
  signal?: AbortSignal;
  timeoutMilliseconds?: number;
}

function buildUrl(path: string, query?: Record<string, string | number | null | undefined>): string {
  const url = new URL(`${getFactoryApiBaseUrl()}/api/v1${path}`);
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value !== undefined && value !== null && value !== '') url.searchParams.set(key, String(value));
  }
  return url.toString();
}

async function send(url: string, options: RequestOptions, accept: string): Promise<Response> {
  const timeoutSignal = options.timeoutMilliseconds ? AbortSignal.timeout(options.timeoutMilliseconds) : undefined;
  const signal = options.signal && timeoutSignal ? AbortSignal.any([options.signal, timeoutSignal]) : options.signal ?? timeoutSignal;
  const headers: Record<string, string> = { Accept: accept };
  if (options.body !== undefined) headers['Content-Type'] = 'application/json';
  try {
    return await fetch(url, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal,
      cache: 'no-store',
    });
  } catch (error) {
    if (options.signal?.aborted) throw error;
    throw new FactoryApiError('The Task Factory service is not reachable.', 0, 'OFFLINE');
  }
}

async function toApiError(response: Response): Promise<FactoryApiError> {
  let message = `Request failed with status ${response.status}.`;
  let code: string | undefined;
  try {
    const envelope = (await response.json()) as FactoryEnvelope<unknown>;
    if (envelope?.error?.message) message = envelope.error.message;
    code = envelope?.error?.code;
  } catch { /* non-JSON error body */ }
  // The write proxy answers 502 SERVICE_UNREACHABLE when it cannot reach the service.
  if (code === 'SERVICE_UNREACHABLE') return new FactoryApiError(message, 0, 'OFFLINE');
  const retryAfterHeader = Number(response.headers.get('Retry-After'));
  const retryAfterSeconds = Number.isFinite(retryAfterHeader) && retryAfterHeader > 0 ? retryAfterHeader : undefined;
  return new FactoryApiError(message, response.status, code, retryAfterSeconds);
}

async function requestEnvelope<TData>(path: string, options: RequestOptions = {}, query?: Record<string, string | number | null | undefined>): Promise<{ data: TData; meta: FactoryMeta }> {
  return requestEnvelopeAt<TData>(buildUrl(path, query), options);
}

async function requestEnvelopeAt<TData>(url: string, options: RequestOptions): Promise<{ data: TData; meta: FactoryMeta }> {
  const response = await send(url, options, 'application/json');
  if (!response.ok) throw await toApiError(response);
  const envelope = (await response.json()) as FactoryEnvelope<TData>;
  if (envelope.error) throw new FactoryApiError(envelope.error.message, response.status, envelope.error.code);
  return { data: envelope.data as TData, meta: envelope.meta ?? {} };
}

export interface CursorPage<TItem> { items: TItem[]; nextCursor: string | null; total: number | null }

export async function fetchFactoryHealth(options: RequestOptions = {}): Promise<FactoryHealth> {
  return (await requestEnvelope<FactoryHealth>('/health', options)).data;
}

export async function fetchFactoryTasks(
  query: { cursor?: string | null; pageSize?: number; category?: string | null; search?: string | null },
  options: RequestOptions = {},
): Promise<CursorPage<FactoryTaskSummary>> {
  const { data, meta } = await requestEnvelope<FactoryTaskSummary[]>('/tasks', options, query);
  return { items: data ?? [], nextCursor: meta.nextCursor ?? null, total: meta.total ?? null };
}

export async function fetchFactoryTask(taskSlug: string, options: RequestOptions = {}): Promise<FactoryTaskDetail> {
  return (await requestEnvelope<FactoryTaskDetail>(`/tasks/${encodeURIComponent(taskSlug)}`, options)).data;
}

export async function fetchFactoryTaskFile(taskSlug: string, fileKind: FactoryFileKind, options: RequestOptions = {}): Promise<string> {
  const response = await send(buildUrl(`/tasks/${encodeURIComponent(taskSlug)}/files/${fileKind}`), options, 'text/plain');
  if (!response.ok) throw await toApiError(response);
  return response.text();
}

export function getFactoryTaskArchiveUrl(taskSlug: string): string {
  return buildUrl(`/tasks/${encodeURIComponent(taskSlug)}/archive`);
}

export async function fetchFactoryRuns(
  query: { cursor?: string | null; pageSize?: number; status?: FactoryRunStatus | null },
  options: RequestOptions = {},
): Promise<CursorPage<FactoryRun>> {
  const { data, meta } = await requestEnvelope<FactoryRun[]>('/runs', options, query);
  return { items: data ?? [], nextCursor: meta.nextCursor ?? null, total: meta.total ?? null };
}

export async function createFactoryRun(request: FactoryCreateRunRequest, options: RequestOptions = {}): Promise<FactoryRun> {
  return (await requestEnvelopeAt<FactoryRun>(`${FACTORY_WRITE_BASE_PATH}/runs`, { ...options, method: 'POST', body: request })).data;
}

export async function fetchFactoryRun(runId: string, options: RequestOptions = {}): Promise<FactoryRun> {
  return (await requestEnvelope<FactoryRun>(`/runs/${encodeURIComponent(runId)}`, options)).data;
}

export async function cancelFactoryRun(runId: string, options: RequestOptions = {}): Promise<FactoryRun> {
  return (await requestEnvelopeAt<FactoryRun>(`${FACTORY_WRITE_BASE_PATH}/runs/${encodeURIComponent(runId)}/cancel`, { ...options, method: 'POST' })).data;
}

/** SSE stream URL. `lastEventId` resumes after a manual reconnect. */
export function getFactoryRunEventsUrl(runId: string, lastEventId?: string | null): string {
  return buildUrl(`/runs/${encodeURIComponent(runId)}/events`, { lastEventId: lastEventId ?? undefined });
}

/** Field names the service uses where they differ from `FactoryEvidenceSummary`. */
interface ServiceEvidenceSummary extends Partial<FactoryEvidenceSummary> {
  distinctCategories?: string[];
  lastValidatedAt?: string | null;
}

const DOCKER_EXECUTION_MODE = 'harbor-docker';

/** Maps the service's evidence summary onto the shape the UI reads. */
export function toEvidenceSummary(serviceSummary: ServiceEvidenceSummary): FactoryEvidenceSummary {
  const executionMode = serviceSummary.executionMode ?? '';
  return {
    ...serviceSummary,
    totalTasks: serviceSummary.totalTasks ?? 0,
    categories: serviceSummary.categories ?? serviceSummary.distinctCategories ?? [],
    allNopZero: serviceSummary.allNopZero ?? false,
    allOracleOne: serviceSummary.allOracleOne ?? false,
    allLintPassed: serviceSummary.allLintPassed ?? false,
    repeatTrials: serviceSummary.repeatTrials ?? 0,
    executionMode,
    // "Docker execution" means the evidence itself came from Harbor in Docker.
    dockerAvailable: serviceSummary.dockerAvailable ?? executionMode === DOCKER_EXECUTION_MODE,
    generatedAt: serviceSummary.generatedAt ?? serviceSummary.lastValidatedAt ?? null,
  };
}

export async function fetchFactoryEvidenceSummary(options: RequestOptions = {}): Promise<FactoryEvidenceSummary> {
  return toEvidenceSummary((await requestEnvelope<ServiceEvidenceSummary>('/evidence/summary', options)).data);
}
