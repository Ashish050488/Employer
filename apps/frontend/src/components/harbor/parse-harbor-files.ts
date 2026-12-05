// FILE: src/components/harbor/parse-harbor-files.ts
// Pure parsers for the Harbor pipeline's files. No file system access here so
// they can be unit-tested directly.
//
// task.toml: only a handful of flat `key = "value"` lines are needed, so a
// line reader is used instead of adding a TOML dependency.
//
// mutation-report.json: OPTIONAL and its exact shape is owned by the Python
// pipeline, so the parser is deliberately lenient — it accepts the common
// spellings (killed / total / total_mutants / kill_rate) at the top level and
// per task under `tasks` or `results`, and returns null when nothing usable
// is found. A missing or malformed report never breaks the page.

import type { HarborMutationReport, HarborMutationScore, HarborTaskMetadata } from './harbor-evidence-types';

function readTomlString(taskToml: string, key: string): string {
  const match = taskToml.match(new RegExp(`^\\s*${key}\\s*=\\s*"([^"]*)"`, 'm'));
  return match ? match[1] : '';
}

export function parseTaskMetadata(taskToml: string): HarborTaskMetadata {
  return {
    description: readTomlString(taskToml, 'description'),
    category: readTomlString(taskToml, 'category'),
    difficulty: readTomlString(taskToml, 'difficulty'),
    generatorMode: readTomlString(taskToml, 'generator_mode'),
    releaseTag: readTomlString(taskToml, 'release_tag'),
  };
}

type LooseRecord = Record<string, unknown>;

function readNumber(record: LooseRecord, keys: string[]): number | null {
  for (const key of keys) {
    const value = record[key];
    if (typeof value === 'number' && Number.isFinite(value)) return value;
  }
  return null;
}

function toMutationScore(record: LooseRecord): HarborMutationScore | null {
  const killed = readNumber(record, ['killed', 'killed_mutants', 'mutants_killed']);
  const survived = readNumber(record, ['survived', 'survived_mutants', 'mutants_survived']);
  const totalField = readNumber(record, ['total', 'total_mutants', 'mutants', 'mutant_count']);
  const total = totalField ?? (killed != null && survived != null ? killed + survived : null);
  let killRate = readNumber(record, ['kill_rate', 'killRate', 'mutation_score', 'score']);
  if (killRate != null && killRate > 1) killRate /= 100;
  if (killRate == null && killed != null && total) killRate = killed / total;
  if (killRate == null) return null;
  return {
    killed: killed ?? Math.round(killRate * (total ?? 0)),
    total: total ?? 0,
    killRate: Math.max(0, Math.min(1, killRate)),
  };
}

export function parseMutationReport(raw: unknown): HarborMutationReport | null {
  if (!raw || typeof raw !== 'object') return null;
  const root = raw as LooseRecord;
  const entries = Array.isArray(root.tasks) ? root.tasks : Array.isArray(root.results) ? root.results : [];
  const bySlug: Record<string, HarborMutationScore> = {};
  for (const entry of entries) {
    if (!entry || typeof entry !== 'object') continue;
    const record = entry as LooseRecord;
    const slug = typeof record.slug === 'string' ? record.slug : typeof record.task === 'string' ? record.task : null;
    const score = toMutationScore(record);
    if (slug && score) bySlug[slug] = score;
  }
  const summary = root.summary && typeof root.summary === 'object' ? (root.summary as LooseRecord) : root;
  let overall = toMutationScore(summary);
  const scores = Object.values(bySlug);
  if (!overall && scores.length > 0) {
    const killed = scores.reduce((sum, score) => sum + score.killed, 0);
    const total = scores.reduce((sum, score) => sum + score.total, 0);
    const killRate = total > 0 ? killed / total : scores.reduce((sum, score) => sum + score.killRate, 0) / scores.length;
    overall = { killed, total, killRate };
  }
  if (!overall && scores.length === 0) return null;
  return { overall, bySlug };
}
