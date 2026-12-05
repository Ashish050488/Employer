// FILE: src/components/factory/shared/CodeView.tsx
// Read-only code with line numbers and light syntax highlighting.
import { memo } from 'react';
import { highlightLine } from './highlight-code';
import type { CodeLanguage, CodeToken } from './highlight-code';

export const HighlightedText = memo(function HighlightedText({ tokens }: { tokens: CodeToken[] }) {
  return <>{tokens.map((token, index) => token.kind === 'plain' ? token.text : <span key={index} className={`tok-${token.kind}`}>{token.text}</span>)}</>;
});

export default function CodeView({ code, language, label }: { code: string; language: CodeLanguage; label: string }) {
  const lines = code.replace(/\n$/, '').split('\n');
  return (
    <pre className="fx-code" aria-label={label} tabIndex={0}>
      <code>
        {lines.map((line, index) => (
          <span key={index} className="fx-code-line">
            <span className="fx-code-number">{index + 1}</span>
            <span className="fx-code-text"><HighlightedText tokens={highlightLine(line, language)} /></span>
          </span>
        ))}
      </code>
    </pre>
  );
}
