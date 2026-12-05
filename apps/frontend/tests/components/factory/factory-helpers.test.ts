import { describe, it, expect } from 'vitest';
import { parseUnifiedDiff } from '@/components/factory/shared/parse-unified-diff';
import { highlightLine, detectLanguage } from '@/components/factory/shared/highlight-code';
import { validateRunForm, toCreateRunRequest } from '@/components/factory/runs/run-form-rules';
import { formatDuration, formatPercent } from '@/components/factory/shared/factory-format';
import { parseMutationReport, parseTaskMetadata } from '@/components/harbor/parse-harbor-files';

const PATCH = [
  'diff --git a/src/click/types.py b/src/click/types.py',
  'index 1..2 100644',
  '--- a/src/click/types.py',
  '+++ b/src/click/types.py',
  '@@ -10,3 +10,4 @@ class X:',
  ' keep = 1',
  '-old = 2',
  '+new = 2',
  '+extra = 3',
  ' tail = 4',
].join('\n');

describe('parseUnifiedDiff', () => {
  it('numbers old and new lines and counts changes', () => {
    const [file] = parseUnifiedDiff(PATCH);
    expect(file.path).toBe('src/click/types.py');
    expect(file.additions).toBe(2);
    expect(file.deletions).toBe(1);
    const added = file.lines.filter((line) => line.kind === 'add');
    expect(added.map((line) => line.newNumber)).toEqual([11, 12]);
    expect(file.lines.find((line) => line.kind === 'remove')?.oldNumber).toBe(11);
  });
});

describe('highlightLine', () => {
  it('tokenises python keywords, strings and comments', () => {
    const tokens = highlightLine('def run(): return "x"  # note', 'python');
    expect(tokens.find((token) => token.kind === 'keyword')?.text).toBe('def');
    expect(tokens.some((token) => token.kind === 'string' && token.text === '"x"')).toBe(true);
    expect(tokens.at(-1)?.kind).toBe('comment');
    expect(tokens.map((token) => token.text).join('')).toBe('def run(): return "x"  # note');
  });
  it('detects languages from file names', () => {
    expect(detectLanguage('tests/test_a.py')).toBe('python');
    expect(detectLanguage('environment/Dockerfile')).toBe('dockerfile');
  });
});

describe('run form rules', () => {
  it('requires count only for kinds that generate', () => {
    expect(validateRunForm({ kind: 'generate', count: '0', mode: 'blueprint', repeat: '2' }).count).toBeTruthy();
    expect(validateRunForm({ kind: 'validate', count: 'x', mode: 'blueprint', repeat: '2' })).toEqual({});
    expect(validateRunForm({ kind: 'run-all', count: '3', mode: 'llm', repeat: '9' }).repeat).toBeTruthy();
  });
  it('builds a request with only the relevant fields', () => {
    expect(toCreateRunRequest({ kind: 'validate', count: '3', mode: 'blueprint', repeat: '2' })).toEqual({ kind: 'validate', repeat: 2 });
    expect(toCreateRunRequest({ kind: 'generate', count: '4', mode: 'llm', repeat: '2' })).toEqual({ kind: 'generate', count: 4, mode: 'llm' });
  });
});

describe('formatting', () => {
  it('formats durations and percentages', () => {
    expect(formatDuration(61000)).toBe('1m 01s');
    expect(formatDuration(null)).toBe('—');
    expect(formatPercent(0.905)).toBe('91%');
  });
});

describe('harbor file parsers', () => {
  it('reads task.toml metadata', () => {
    const metadata = parseTaskMetadata('[metadata]\ncategory = "types"\ngenerator_mode = "llm"\n');
    expect(metadata.category).toBe('types');
    expect(metadata.generatorMode).toBe('llm');
  });
  it('accepts several mutation report shapes and rejects junk', () => {
    expect(parseMutationReport({ tasks: [{ slug: 'a', killed: 9, total: 10 }] })?.overall?.killRate).toBeCloseTo(0.9);
    expect(parseMutationReport({ kill_rate: 75 })?.overall?.killRate).toBeCloseTo(0.75);
    expect(parseMutationReport({ nothing: true })).toBeNull();
    expect(parseMutationReport(null)).toBeNull();
  });
});

describe('toEvidenceSummary', () => {
  it('maps the service field names onto the UI shape', async () => {
    const { toEvidenceSummary } = await import('@/api/factory-api');
    const summary = toEvidenceSummary({
      totalTasks: 6,
      distinctCategories: ['types', 'parsing'],
      allNopZero: true,
      allOracleOne: true,
      allLintPassed: true,
      repeatTrials: 2,
      executionMode: 'local-worktree',
      lastValidatedAt: '2026-12-05T18:58:40Z',
    });
    expect(summary.categories).toEqual(['types', 'parsing']);
    expect(summary.generatedAt).toBe('2026-12-05T18:58:40Z');
    expect(summary.dockerAvailable).toBe(false);
  });

  it('treats evidence produced by Harbor in Docker as Docker execution', async () => {
    const { toEvidenceSummary } = await import('@/api/factory-api');
    expect(toEvidenceSummary({ executionMode: 'harbor-docker' }).dockerAvailable).toBe(true);
  });
});

describe('highlightLine docstrings', () => {
  it('treats a one-line docstring as a single string token', () => {
    const tokens = highlightLine('    """Used to confirm or provide a value."""', 'python');
    expect(tokens.filter((token) => token.kind === 'keyword')).toEqual([]);
    expect(tokens.some((token) => token.kind === 'string' && token.text.startsWith('"""'))).toBe(true);
  });
});

describe('factory api mappers', () => {
  it('maps the service task, detail and run shapes onto the ui types', async () => {
    const { toTaskSummary, toTaskDetail, toRun } = await import('@/api/factory-api-mappers');
    expect(toTaskSummary({ slug: 'click-a', category: 'types', difficulty: 'medium', generatorMode: 'blueprint' }).taskSlug).toBe('click-a');
    const detail = toTaskDetail({
      slug: 'click-a', passToPass: ['t1', 't2'], passToPassCount: 2356,
      taskToml: { schema_version: '1.4', metadata: { repo: 'pallets/click', base_commit: 'abc' }, task: { authors: [{ name: 'x' }] } },
    });
    expect(detail.passToPass).toEqual({ sample: ['t1', 't2'], count: 2356 });
    expect(detail.repository).toBe('pallets/click');
    expect(detail.taskToml).toContain('[metadata]');
    expect(detail.taskToml).toContain('[[task.authors]]');
    const run = toRun({ runId: 'run_1', kind: 'validate', status: 'failed', parameters: { repeat: 1 }, progress: { completedSteps: 0, totalSteps: 1 }, resultSummary: { errorCode: 'STEP_FAILED' } });
    expect(run.repeat).toBe(1);
    expect(run.errorMessage).toBe('step failed');
  });
});
