// FILE: src/components/harbor/HarborPatchView.tsx
// A unified diff with added / removed / hunk lines tinted, so the reference
// patch reads like a code review rather than a wall of text.

const LINE_CLASS_BY_PREFIX: Array<[string, string]> = [
  ['+++', 'harbor-diff-meta'],
  ['---', 'harbor-diff-meta'],
  ['diff ', 'harbor-diff-meta'],
  ['index ', 'harbor-diff-meta'],
  ['@@', 'harbor-diff-hunk'],
  ['+', 'harbor-diff-add'],
  ['-', 'harbor-diff-remove'],
];

function classifyLine(line: string): string | undefined {
  return LINE_CLASS_BY_PREFIX.find(([prefix]) => line.startsWith(prefix))?.[1];
}

export default function HarborPatchView({ patch }: { patch: string }) {
  if (!patch) return <p className="px-4 pb-4 text-xs text-zinc-500">No reference patch found.</p>;
  return (
    <pre className="harbor-code hm-mono whitespace-pre text-zinc-300">
      {patch.split('\n').map((line, index) => (
        <span key={index} className={classifyLine(line) ?? 'block'}>{line || ' '}</span>
      ))}
    </pre>
  );
}
