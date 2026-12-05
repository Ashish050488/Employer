// FILE: src/types/factory.ts
// The Task Factory service contract (apps/harbor-pipeline API, /api/v1).
// Every response is wrapped in { data, meta, error } with camelCase keys.

export interface FactoryEnvelope<TData> {
  data: TData | null;
  meta?: FactoryMeta | null;
  error?: FactoryErrorBody | null;
}

export interface FactoryMeta {
  nextCursor?: string | null;
  total?: number | null;
  pageSize?: number | null;
}

export interface FactoryErrorBody {
  code?: string;
  message: string;
}

export interface FactoryHealth {
  status: string;
  version?: string;
  queueDepth?: number;
  dockerAvailable?: boolean;
}

export interface FactoryValidation {
  nopRewards: Array<number | null>;
  oracleRewards: Array<number | null>;
  lintPassed: boolean;
  executionMode: string;
  validatedAt?: string | null;
}

export interface FactoryTaskSummary {
  taskSlug: string;
  title?: string | null;
  description?: string | null;
  category: string;
  difficulty: string;
  generatorMode: string;
  failToPassCount: number;
  passToPassCount: number;
  latestValidation?: FactoryValidation | null;
  mutationKillRate?: number | null;
  createdAt?: string | null;
}

export interface FactoryTaskDetail extends FactoryTaskSummary {
  instructionMarkdown: string;
  taskToml: string;
  failToPass: string[];
  passToPass: { sample: string[]; count: number };
  baseCommit?: string | null;
  repository?: string | null;
  releaseTag?: string | null;
}

export type FactoryFileKind = 'solution-patch' | 'feature-tests' | 'task-toml' | 'dockerfile' | 'instruction';

export type FactoryRunKind = 'generate' | 'validate' | 'mutate' | 'run-all';
export type FactoryRunStatus = 'queued' | 'running' | 'succeeded' | 'failed' | 'cancelled';
export type FactoryGenerationMode = 'auto' | 'blueprint' | 'llm';

export interface FactoryRunProgress {
  completedSteps: number;
  totalSteps: number;
  currentStep?: string | null;
}

export interface FactoryRun {
  runId: string;
  kind: FactoryRunKind;
  status: FactoryRunStatus;
  progress?: FactoryRunProgress | null;
  durationMs?: number | null;
  createdAt?: string | null;
  startedAt?: string | null;
  finishedAt?: string | null;
  count?: number | null;
  mode?: string | null;
  repeat?: number | null;
  errorMessage?: string | null;
}

export interface FactoryCreateRunRequest {
  kind: FactoryRunKind;
  count?: number;
  mode?: FactoryGenerationMode;
  repeat?: number;
}

export interface FactoryEvidenceSummary {
  totalTasks: number;
  categories: string[];
  allNopZero: boolean;
  allOracleOne: boolean;
  allLintPassed: boolean;
  repeatTrials: number;
  executionMode: string;
  dockerAvailable: boolean;
  mutationKillRate?: number | null;
  generatedAt?: string | null;
  foundationRepository?: string | null;
  baseCommit?: string | null;
}

/** Where a server-rendered page got its data. */
export type FactoryDataSource = 'live' | 'snapshot';

export interface FactorySourced<TData> {
  data: TData;
  source: FactoryDataSource;
}

export const ACTIVE_RUN_STATUSES: readonly FactoryRunStatus[] = ['queued', 'running'];
