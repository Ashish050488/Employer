// FILE: src/components/harbor/load-harbor-state.ts
// Server-only reader for the Harbor pipeline's on-disk output: the evidence
// report and each generated task folder. Async (fs/promises) so the /harbor
// page can stream the task list behind a Suspense boundary instead of
// blocking the first byte on every file read.

import fs from 'node:fs';
import { readFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import type {
  HarborEvidenceReport, HarborLoadedTask, HarborMutationReport, HarborTaskEvidence,
} from './harbor-evidence-types';
import { parseMutationReport, parseTaskMetadata } from './parse-harbor-files';

export function resolvePipelineDirectory(): string {
  const candidates = [
    path.resolve(process.cwd(), '../harbor-pipeline'),
    path.resolve(process.cwd(), 'apps/harbor-pipeline'),
  ];
  return candidates.find((directory) => fs.existsSync(directory)) ?? candidates[0];
}

async function readTextOrEmpty(filePath: string): Promise<string> {
  try {
    return await readFile(filePath, 'utf-8');
  } catch {
    return '';
  }
}

async function readJsonArray(filePath: string): Promise<string[]> {
  const text = await readTextOrEmpty(filePath);
  if (!text) return [];
  try {
    const parsed: unknown = JSON.parse(text);
    return Array.isArray(parsed) ? (parsed as string[]) : [];
  } catch {
    return [];
  }
}

export async function loadHarborEvidence(): Promise<HarborEvidenceReport | null> {
  const evidencePath = path.join(resolvePipelineDirectory(), 'evidence', 'evidence.json');
  const text = await readTextOrEmpty(evidencePath);
  if (!text) return null;
  try {
    return JSON.parse(text) as HarborEvidenceReport;
  } catch {
    return null;
  }
}

/** evidence/mutation-report.json is optional; absent or unreadable → null. */
export async function loadHarborMutationReport(): Promise<HarborMutationReport | null> {
  const reportPath = path.join(resolvePipelineDirectory(), 'evidence', 'mutation-report.json');
  const text = await readTextOrEmpty(reportPath);
  if (!text) return null;
  try {
    return parseMutationReport(JSON.parse(text));
  } catch {
    return null;
  }
}

async function loadOneTask(
  tasksDirectory: string,
  slug: string,
  evidence: HarborTaskEvidence | undefined,
  mutationReport: HarborMutationReport | null,
): Promise<HarborLoadedTask | null> {
  const taskPath = path.join(tasksDirectory, slug);
  const taskToml = await readTextOrEmpty(path.join(taskPath, 'task.toml'));
  if (!taskToml) return null;
  const [instruction, patch, failToPass, passToPass] = await Promise.all([
    readTextOrEmpty(path.join(taskPath, 'instruction.md')),
    readTextOrEmpty(path.join(taskPath, 'solution', 'solution.patch')),
    readJsonArray(path.join(taskPath, 'tests', 'fail_to_pass.json')),
    readJsonArray(path.join(taskPath, 'tests', 'pass_to_pass.json')),
  ]);
  return {
    slug, instruction, patch, taskToml, failToPass,
    passToPassCount: passToPass.length,
    metadata: parseTaskMetadata(taskToml),
    evidence,
    mutation: mutationReport?.bySlug[slug],
  };
}

export async function loadHarborTasks(
  evidence: HarborEvidenceReport | null,
  mutationReport: HarborMutationReport | null,
): Promise<HarborLoadedTask[]> {
  const tasksDirectory = path.join(resolvePipelineDirectory(), 'tasks');
  let entries: fs.Dirent[] = [];
  try {
    entries = await readdir(tasksDirectory, { withFileTypes: true });
  } catch {
    return [];
  }
  const evidenceBySlug = new Map((evidence?.tasks ?? []).map((task) => [task.slug, task]));
  const tasks = await Promise.all(
    entries
      .filter((entry) => entry.isDirectory())
      .map((entry) => loadOneTask(tasksDirectory, entry.name, evidenceBySlug.get(entry.name), mutationReport)),
  );
  return tasks
    .filter((task): task is HarborLoadedTask => task !== null)
    .sort((first, second) => first.slug.localeCompare(second.slug));
}
