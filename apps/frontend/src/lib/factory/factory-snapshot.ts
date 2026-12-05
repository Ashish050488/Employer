// FILE: src/lib/factory/factory-snapshot.ts
// Server-only fallback when the Task Factory service is offline: the same
// shapes the API returns, built from apps/harbor-pipeline/tasks and evidence
// on disk. Read-only pages render from this so they never go blank.

import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import {
  loadHarborEvidence, loadHarborMutationReport, loadHarborTasks, resolvePipelineDirectory,
} from '@/components/harbor/load-harbor-state';
import type { HarborEvidenceReport, HarborLoadedTask } from '@/components/harbor/harbor-evidence-types';
import type {
  FactoryEvidenceSummary, FactoryFileKind, FactoryTaskDetail, FactoryTaskSummary,
} from '@/types/factory';

const PASS_TO_PASS_SAMPLE_SIZE = 12;

function firstHeading(markdown: string): string | null {
  const match = markdown.match(/^#\s+(.+)$/m);
  return match ? match[1].replace(/`/g, '').trim() : null;
}

function toSummary(task: HarborLoadedTask): FactoryTaskSummary {
  const evidence = task.evidence;
  return {
    taskSlug: task.slug,
    title: firstHeading(task.instruction),
    description: task.metadata.description || null,
    category: task.metadata.category || evidence?.category || 'uncategorised',
    difficulty: task.metadata.difficulty || evidence?.difficulty || 'medium',
    generatorMode: task.metadata.generatorMode || 'blueprint',
    failToPassCount: task.failToPass.length,
    passToPassCount: task.passToPassCount,
    latestValidation: evidence ? {
      nopRewards: evidence.nop_runs.map((run) => run.reward),
      oracleRewards: evidence.oracle_runs.map((run) => run.reward),
      lintPassed: evidence.lint_passed,
      executionMode: evidence.nop_runs[0]?.mode ?? evidence.oracle_runs[0]?.mode ?? 'unknown',
    } : null,
    mutationKillRate: task.mutation?.killRate ?? null,
  };
}

async function loadAll(): Promise<{ evidence: HarborEvidenceReport | null; tasks: HarborLoadedTask[] }> {
  const [evidence, mutationReport] = await Promise.all([loadHarborEvidence(), loadHarborMutationReport()]);
  return { evidence, tasks: await loadHarborTasks(evidence, mutationReport) };
}

export async function loadSnapshotTasks(): Promise<FactoryTaskSummary[]> {
  return (await loadAll()).tasks.map(toSummary);
}

async function readPassToPass(slug: string): Promise<string[]> {
  try {
    const text = await readFile(path.join(resolvePipelineDirectory(), 'tasks', slug, 'tests', 'pass_to_pass.json'), 'utf-8');
    const parsed: unknown = JSON.parse(text);
    return Array.isArray(parsed) ? (parsed as string[]) : [];
  } catch {
    return [];
  }
}

export async function loadSnapshotTask(taskSlug: string): Promise<FactoryTaskDetail | null> {
  const { evidence, tasks } = await loadAll();
  const task = tasks.find((candidate) => candidate.slug === taskSlug);
  if (!task) return null;
  const passToPass = await readPassToPass(taskSlug);
  return {
    ...toSummary(task),
    instructionMarkdown: task.instruction,
    taskToml: task.taskToml,
    failToPass: task.failToPass,
    passToPass: { sample: passToPass.slice(0, PASS_TO_PASS_SAMPLE_SIZE), count: passToPass.length },
    baseCommit: task.evidence?.base_commit ?? evidence?.base_commit ?? null,
    repository: evidence?.foundation_repo ?? null,
    releaseTag: task.metadata.releaseTag || null,
  };
}

async function findFeatureTestFile(testsDirectory: string): Promise<string | null> {
  try {
    const names = await readdir(testsDirectory);
    const testFile = names.find((name) => name.startsWith('test_') && name.endsWith('.py'));
    return testFile ? path.join(testsDirectory, testFile) : null;
  } catch {
    return null;
  }
}

export async function loadSnapshotTaskFile(taskSlug: string, fileKind: FactoryFileKind): Promise<string | null> {
  if (!/^[a-z0-9-]+$/i.test(taskSlug)) return null;
  const taskDirectory = path.join(resolvePipelineDirectory(), 'tasks', taskSlug);
  const filePathByKind: Record<Exclude<FactoryFileKind, 'feature-tests'>, string> = {
    'solution-patch': path.join(taskDirectory, 'solution', 'solution.patch'),
    'task-toml': path.join(taskDirectory, 'task.toml'),
    dockerfile: path.join(taskDirectory, 'environment', 'Dockerfile'),
    instruction: path.join(taskDirectory, 'instruction.md'),
  };
  const filePath = fileKind === 'feature-tests' ? await findFeatureTestFile(path.join(taskDirectory, 'tests')) : filePathByKind[fileKind];
  if (!filePath) return null;
  try {
    return await readFile(filePath, 'utf-8');
  } catch {
    return null;
  }
}

export async function loadSnapshotEvidenceSummary(): Promise<FactoryEvidenceSummary | null> {
  const [evidence, mutationReport] = await Promise.all([loadHarborEvidence(), loadHarborMutationReport()]);
  if (!evidence) return null;
  return {
    totalTasks: evidence.total_tasks,
    categories: evidence.distinct_categories,
    allNopZero: evidence.all_nop_zero,
    allOracleOne: evidence.all_oracle_one,
    allLintPassed: evidence.all_lint_passed,
    repeatTrials: evidence.repeat_trials,
    executionMode: evidence.execution_mode,
    dockerAvailable: evidence.docker_available,
    mutationKillRate: mutationReport?.overall?.killRate ?? null,
    generatedAt: evidence.generated_at,
    foundationRepository: evidence.foundation_repo,
    baseCommit: evidence.base_commit,
  };
}
