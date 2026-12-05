// FILE: src/components/factory/shared/DiffViewer.tsx
// A unified diff as a code review: one collapsible section per file with its
// +/− counts, old and new line numbers, tinted added/removed lines and syntax
// highlighting of the code itself.
import { ChevronRight, FilePlus2, FileCode2 } from 'lucide-react';
import { parseUnifiedDiff } from './parse-unified-diff';
import { detectLanguage, highlightLine } from './highlight-code';
import { HighlightedText } from './CodeView';

const SIGN_BY_KIND = { add: '+', remove: '−', context: '', hunk: '' } as const;

export default function DiffViewer({ patch }: { patch: string }) {
  const files = parseUnifiedDiff(patch);
  if (files.length === 0) return <pre className="fx-code" style={{ padding: 16 }}>{patch || 'Empty patch.'}</pre>;
  const totalAdditions = files.reduce((sum, file) => sum + file.additions, 0);
  const totalDeletions = files.reduce((sum, file) => sum + file.deletions, 0);
  return (
    <div>
      <p className="fx-muted" style={{ margin: 0, padding: '10px 14px', fontSize: 'var(--fx-text-sm)', borderBottom: '1px solid var(--fx-border)' }}>
        {files.length} file{files.length === 1 ? '' : 's'} changed ·{' '}
        <span style={{ color: 'var(--fx-success)' }}>+{totalAdditions}</span>{' '}
        <span style={{ color: 'var(--fx-danger)' }}>−{totalDeletions}</span>
      </p>
      {files.map((file) => {
        const language = detectLanguage(file.path);
        return (
          <details key={file.path} open style={{ borderBottom: '1px solid var(--fx-border)' }}>
            <summary className="fx-diff-file">
              <span style={{ display: 'flex', alignItems: 'center', gap: 6, minWidth: 0 }}>
                <ChevronRight size={13} className="ui-chevron" aria-hidden />
                {file.isNew ? <FilePlus2 size={13} aria-hidden /> : <FileCode2 size={13} aria-hidden />}
                <span style={{ overflowWrap: 'anywhere' }}>{file.path}</span>
                {file.isNew && <span className="fx-badge" data-tone="success">new</span>}
              </span>
              <span style={{ flexShrink: 0 }}>
                <span style={{ color: 'var(--fx-success)' }}>+{file.additions}</span>{' '}
                <span style={{ color: 'var(--fx-danger)' }}>−{file.deletions}</span>
              </span>
            </summary>
            <pre className="fx-code" style={{ borderRadius: 0, maxHeight: 560 }} tabIndex={0} aria-label={`Changes to ${file.path}`}>
              <code>
                {file.lines.map((line, index) => (
                  <span key={index} className="fx-diff-line" data-kind={line.kind}>
                    <span className="fx-code-number">{line.oldNumber ?? ''}</span>
                    <span className="fx-code-number">{line.newNumber ?? ''}</span>
                    <span className="fx-diff-sign" aria-hidden>{SIGN_BY_KIND[line.kind]}</span>
                    <span className="fx-code-text">
                      {line.kind === 'hunk' ? line.text : <HighlightedText tokens={highlightLine(line.text, language)} />}
                    </span>
                  </span>
                ))}
              </code>
            </pre>
          </details>
        );
      })}
    </div>
  );
}
