// FILE: src/api/factory-api-mappers.ts
// Maps the Task Factory service's response shapes onto the UI types.
//
// The service names a task by `slug`, sends task.toml as parsed JSON, sends
// pass-to-pass as a plain list with a separate count, and nests run options
// under `parameters` with failures under `resultSummary`. The UI types predate
// the service, so every read goes through these functions; each accepts both
// spellings so older snapshots and the live service render the same.

import type {
  FactoryRun, FactoryRunProgress, FactoryTaskDetail, FactoryTaskSummary, FactoryValidation,
} from '@/types/factory';

type LooseRecord = Record<string, unknown>;

function readString(record: LooseRecord, ...keys: string[]): string | null {
  for (const key of keys) {
    const value = record[key];
    if (typeof value === 'string' && value) return value;
  }
  return null;
}

function readNumber(record: LooseRecord, ...keys: string[]): number | null {
  for (const key of keys) {
    const value = record[key];
    if (typeof value === 'number' && Number.isFinite(value)) return value;
  }
  return null;
}

function asRecord(value: unknown): LooseRecord {
  return value && typeof value === 'object' && !Array.isArray(value) ? (value as LooseRecord) : {};
}

function toValidation(value: unknown): FactoryValidation | null {
  if (!value || typeof value !== 'object') return null;
  const record = value as LooseRecord;
  return {
    nopRewards: Array.isArray(record.nopRewards) ? (record.nopRewards as Array<number | null>) : [],
    oracleRewards: Array.isArray(record.oracleRewards) ? (record.oracleRewards as Array<number | null>) : [],
    lintPassed: record.lintPassed === true,
    executionMode: readString(record, 'executionMode') ?? 'unknown',
    validatedAt: readString(record, 'validatedAt'),
  };
}

export function toTaskSummary(raw: unknown): FactoryTaskSummary {
  const record = asRecord(raw);
  return {
    taskSlug: readString(record, 'taskSlug', 'slug') ?? '',
    title: readString(record, 'title'),
    description: readString(record, 'description'),
    category: readString(record, 'category') ?? 'uncategorised',
    difficulty: readString(record, 'difficulty') ?? 'unknown',
    generatorMode: readString(record, 'generatorMode') ?? 'unknown',
    failToPassCount: readNumber(record, 'failToPassCount') ?? 0,
    passToPassCount: readNumber(record, 'passToPassCount') ?? 0,
    latestValidation: toValidation(record.latestValidation),
    mutationKillRate: readNumber(record, 'mutationKillRate'),
    createdAt: readString(record, 'createdAt'),
  };
}

function quoteTomlValue(value: unknown): string {
  if (typeof value === 'string') return JSON.stringify(value);
  if (Array.isArray(value)) return `[ ${value.map(quoteTomlValue).join(', ')} ]`;
  return String(value);
}

/** Renders the service's parsed task.toml back into TOML text for display. */
export function toTomlText(value: unknown, sectionPath: string[] = []): string {
  if (typeof value === 'string') return value;
  const record = asRecord(value);
  const scalarLines: string[] = [];
  const sections: string[] = [];
  for (const [key, entry] of Object.entries(record)) {
    const isTableArray = Array.isArray(entry) && entry.length > 0 && entry.every((item) => item && typeof item === 'object' && !Array.isArray(item));
    if (isTableArray) {
      for (const item of entry as LooseRecord[]) sections.push(`[[${[...sectionPath, key].join('.')}]]\n${toTomlText(item, [...sectionPath, key])}`.trimEnd());
    } else if (entry && typeof entry === 'object' && !Array.isArray(entry)) {
      sections.push(`[${[...sectionPath, key].join('.')}]\n${toTomlText(entry, [...sectionPath, key])}`.trimEnd());
    } else {
      scalarLines.push(`${key} = ${quoteTomlValue(entry)}`);
    }
  }
  return [scalarLines.join('\n'), ...sections].filter(Boolean).join('\n\n') + '\n';
}

export function toTaskDetail(raw: unknown): FactoryTaskDetail {
  const record = asRecord(raw);
  const summary = toTaskSummary(record);
  const tomlMetadata = asRecord(asRecord(record.taskToml).metadata);
  const passToPassField = record.passToPass;
  const passToPass = Array.isArray(passToPassField)
    ? { sample: passToPassField as string[], count: summary.passToPassCount || passToPassField.length }
    : { sample: (asRecord(passToPassField).sample as string[] | undefined) ?? [], count: readNumber(asRecord(passToPassField), 'count') ?? summary.passToPassCount };
  return {
    ...summary,
    instructionMarkdown: readString(record, 'instructionMarkdown') ?? '',
    taskToml: toTomlText(record.taskToml ?? ''),
    failToPass: Array.isArray(record.failToPass) ? (record.failToPass as string[]) : [],
    passToPass,
    baseCommit: readString(record, 'baseCommit') ?? readString(tomlMetadata, 'base_commit'),
    repository: readString(record, 'repository') ?? readString(tomlMetadata, 'repo'),
    releaseTag: readString(record, 'releaseTag') ?? readString(tomlMetadata, 'release_tag'),
  };
}

function toProgress(value: unknown): FactoryRunProgress | null {
  const record = asRecord(value);
  const completedSteps = readNumber(record, 'completedSteps');
  const totalSteps = readNumber(record, 'totalSteps');
  if (completedSteps == null || totalSteps == null) return null;
  return { completedSteps, totalSteps, currentStep: readString(record, 'currentStep') };
}

export function toRun(raw: unknown): FactoryRun {
  const record = asRecord(raw);
  const parameters = asRecord(record.parameters);
  const result = asRecord(record.resultSummary);
  const errorCode = readString(result, 'errorCode');
  const errorMessage = readString(record, 'errorMessage') ?? readString(result, 'errorMessage', 'message', 'error')
    ?? (errorCode ? errorCode.replace(/_/g, ' ').toLowerCase() : null);
  return {
    runId: readString(record, 'runId') ?? '',
    kind: (readString(record, 'kind') ?? 'generate') as FactoryRun['kind'],
    status: (readString(record, 'status') ?? 'queued') as FactoryRun['status'],
    progress: toProgress(record.progress),
    durationMs: readNumber(record, 'durationMs'),
    createdAt: readString(record, 'createdAt'),
    startedAt: readString(record, 'startedAt'),
    finishedAt: readString(record, 'finishedAt'),
    count: readNumber(record, 'count') ?? readNumber(parameters, 'count'),
    mode: readString(record, 'mode') ?? readString(parameters, 'mode'),
    repeat: readNumber(record, 'repeat') ?? readNumber(parameters, 'repeat'),
    errorMessage: errorCode === 'RUN_CANCELLED' ? null : errorMessage,
  };
}
