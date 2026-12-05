// FILE: src/components/factory/shared/highlight-code.ts
// A small, dependency-free syntax highlighter for the languages the factory
// shows: Python (tests, patches), TOML and Dockerfile. Line-based and
// regex-driven: good enough to make code scannable, never executed, and the
// output is plain text tokens (rendered as React text, so no HTML injection).

export type TokenKind = 'keyword' | 'string' | 'comment' | 'number' | 'builtin' | 'decorator' | 'plain';
export interface CodeToken { text: string; kind: TokenKind }
export type CodeLanguage = 'python' | 'toml' | 'dockerfile' | 'plain';

const PYTHON_KEYWORDS = new Set([
  'False', 'None', 'True', 'and', 'as', 'assert', 'async', 'await', 'break', 'class', 'continue', 'def', 'del', 'elif',
  'else', 'except', 'finally', 'for', 'from', 'global', 'if', 'import', 'in', 'is', 'lambda', 'nonlocal', 'not', 'or',
  'pass', 'raise', 'return', 'try', 'while', 'with', 'yield', 'match', 'case',
]);
const PYTHON_BUILTINS = new Set([
  'self', 'cls', 'print', 'len', 'range', 'isinstance', 'str', 'int', 'float', 'bool', 'list', 'dict', 'set', 'tuple',
  'super', 'type', 'object', 'Exception', 'ValueError', 'TypeError', 'KeyError',
]);
const DOCKER_INSTRUCTIONS = new Set([
  'FROM', 'RUN', 'CMD', 'COPY', 'ADD', 'WORKDIR', 'ENV', 'ARG', 'ENTRYPOINT', 'EXPOSE', 'USER', 'LABEL', 'VOLUME', 'SHELL',
]);

// Triple-quoted strings come first: a docstring on one line is one string token,
// and an unterminated one (a multi-line docstring's first line) runs to the end.
const TOKEN_PATTERN = /(#.*$)|(""".*?"""|'''.*?'''|""".*$|'''.*$|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')|(@[\w.]+)|(\b\d+(?:\.\d+)?\b)|([A-Za-z_][\w]*)|(\s+|.)/g;

function classifyWord(word: string, language: CodeLanguage, isFirstWord: boolean): TokenKind {
  if (language === 'python') {
    if (PYTHON_KEYWORDS.has(word)) return 'keyword';
    if (PYTHON_BUILTINS.has(word)) return 'builtin';
  }
  if (language === 'dockerfile' && isFirstWord && DOCKER_INSTRUCTIONS.has(word)) return 'keyword';
  if (language === 'toml' && (word === 'true' || word === 'false')) return 'keyword';
  return 'plain';
}

export function highlightLine(line: string, language: CodeLanguage): CodeToken[] {
  if (language === 'plain') return [{ text: line, kind: 'plain' }];
  if (language === 'toml' && /^\s*\[.*\]\s*$/.test(line)) return [{ text: line, kind: 'decorator' }];
  const tokens: CodeToken[] = [];
  let isFirstWord = true;
  for (const match of line.matchAll(TOKEN_PATTERN)) {
    const [text, comment, quoted, decorator, number, word] = match;
    let kind: TokenKind = 'plain';
    if (comment) kind = 'comment';
    else if (quoted) kind = 'string';
    else if (decorator && language === 'python') kind = 'decorator';
    else if (number) kind = 'number';
    else if (word) {
      kind = classifyWord(word, language, isFirstWord);
      if (language === 'toml' && isFirstWord && /^\s*[\w.-]+\s*=/.test(line)) kind = 'builtin';
    }
    if (text.trim()) isFirstWord = false;
    const previous = tokens[tokens.length - 1];
    if (previous && previous.kind === kind) previous.text += text;
    else tokens.push({ text, kind });
  }
  return tokens;
}

export function detectLanguage(fileName: string): CodeLanguage {
  if (fileName.endsWith('.py')) return 'python';
  if (fileName.endsWith('.toml')) return 'toml';
  if (/dockerfile$/i.test(fileName)) return 'dockerfile';
  return 'plain';
}
