// FILE: src/components/factory/shared/parse-unified-diff.ts
// Parses a git unified diff into files and numbered lines for the diff view.

export type DiffLineKind = 'add' | 'remove' | 'context' | 'hunk';
export interface DiffLine { kind: DiffLineKind; text: string; oldNumber: number | null; newNumber: number | null }
export interface DiffFile { path: string; isNew: boolean; isDeleted: boolean; additions: number; deletions: number; lines: DiffLine[] }

const HUNK_HEADER = /^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/;

export function parseUnifiedDiff(patch: string): DiffFile[] {
  const files: DiffFile[] = [];
  let current: DiffFile | null = null;
  let oldNumber = 0;
  let newNumber = 0;
  for (const line of patch.split('\n')) {
    if (line.startsWith('diff --git ')) {
      const match = line.match(/ b\/(.+)$/);
      current = { path: match ? match[1] : line.slice(11), isNew: false, isDeleted: false, additions: 0, deletions: 0, lines: [] };
      files.push(current);
      continue;
    }
    if (!current) continue;
    if (line.startsWith('new file mode')) { current.isNew = true; continue; }
    if (line.startsWith('deleted file mode')) { current.isDeleted = true; continue; }
    if (line.startsWith('index ') || line.startsWith('--- ') || line.startsWith('+++ ') || line.startsWith('\\ No newline')) continue;
    const hunk = line.match(HUNK_HEADER);
    if (hunk) {
      oldNumber = Number(hunk[1]);
      newNumber = Number(hunk[2]);
      current.lines.push({ kind: 'hunk', text: line, oldNumber: null, newNumber: null });
    } else if (line.startsWith('+')) {
      current.additions += 1;
      current.lines.push({ kind: 'add', text: line.slice(1), oldNumber: null, newNumber: newNumber++ });
    } else if (line.startsWith('-')) {
      current.deletions += 1;
      current.lines.push({ kind: 'remove', text: line.slice(1), oldNumber: oldNumber++, newNumber: null });
    } else if (line.startsWith(' ') || line === '') {
      if (current.lines.length === 0) continue;
      current.lines.push({ kind: 'context', text: line.slice(1), oldNumber: oldNumber++, newNumber: newNumber++ });
    }
  }
  for (const file of files) {
    while (file.lines.length > 0 && file.lines[file.lines.length - 1].kind === 'context' && file.lines[file.lines.length - 1].text === '') file.lines.pop();
  }
  return files;
}
