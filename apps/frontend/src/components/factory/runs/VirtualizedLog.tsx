'use client';
// FILE: src/components/factory/runs/VirtualizedLog.tsx
// A log view that stays smooth at 100k+ lines: fixed-height rows, and only
// the rows in (and just around) the viewport are in the DOM. Follows the tail
// while the reader is at the bottom; scrolling up pauses following and shows
// a "Jump to latest" button; scrolling back to the bottom resumes it.

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { MutableRefObject } from 'react';
import { ArrowDown } from 'lucide-react';
import type { LogLine } from './useRunEvents';

const ROW_HEIGHT_PIXELS = 20;
const OVERSCAN_ROWS = 20;
const FOLLOW_THRESHOLD_PIXELS = 32;

const LEVEL_CLASS: Record<string, string> = { error: 'fx-log-error', warning: 'fx-log-warning', warn: 'fx-log-warning' };

function classifyLine(line: LogLine): string | undefined {
  if (line.level) return LEVEL_CLASS[line.level.toLowerCase()];
  if (/\b(error|traceback|failed|unexpected)\b/i.test(line.text)) return 'fx-log-error';
  if (/\b(warn(ing)?)\b/i.test(line.text)) return 'fx-log-warning';
  if (/\b(passed|succeeded|reward[:=]\s*1(\.0)?)\b/i.test(line.text)) return 'fx-log-success';
  return undefined;
}

export default function VirtualizedLog({
  linesRef, lineCount, firstLineNumber = 1, emptyMessage,
}: {
  linesRef: MutableRefObject<LogLine[]>;
  lineCount: number;
  firstLineNumber?: number;
  emptyMessage: string;
}) {
  const viewportRef = useRef<HTMLDivElement>(null);
  const [scrollTop, setScrollTop] = useState(0);
  const [viewportHeight, setViewportHeight] = useState(480);
  const [isFollowing, setIsFollowing] = useState(true);

  useLayoutEffect(() => {
    const viewport = viewportRef.current;
    if (!viewport || typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(() => setViewportHeight(viewport.clientHeight));
    observer.observe(viewport);
    return () => observer.disconnect();
  }, []);

  // Follow the tail: after new lines render, pin to the bottom.
  useLayoutEffect(() => {
    const viewport = viewportRef.current;
    if (!viewport || !isFollowing) return;
    viewport.scrollTop = viewport.scrollHeight;
    setScrollTop(viewport.scrollTop);
  }, [lineCount, isFollowing]);

  const handleScroll = useCallback(() => {
    const viewport = viewportRef.current;
    if (!viewport) return;
    setScrollTop(viewport.scrollTop);
    const distanceFromBottom = viewport.scrollHeight - viewport.scrollTop - viewport.clientHeight;
    setIsFollowing(distanceFromBottom <= FOLLOW_THRESHOLD_PIXELS);
  }, []);

  useEffect(() => { setIsFollowing(true); }, [firstLineNumber]);

  const startIndex = Math.max(0, Math.floor(scrollTop / ROW_HEIGHT_PIXELS) - OVERSCAN_ROWS);
  const endIndex = Math.min(lineCount, Math.ceil((scrollTop + viewportHeight) / ROW_HEIGHT_PIXELS) + OVERSCAN_ROWS);
  const visibleLines = linesRef.current.slice(startIndex, endIndex);

  return (
    <div style={{ position: 'relative' }}>
      <div
        ref={viewportRef}
        className="fx-log"
        onScroll={handleScroll}
        tabIndex={0}
        role="log"
        aria-label="Run log"
        aria-live="off"
      >
        {lineCount === 0
          ? <p className="fx-faint" style={{ margin: 0, padding: 16 }}>{emptyMessage}</p>
          : (
            <div style={{ height: lineCount * ROW_HEIGHT_PIXELS, position: 'relative' }}>
              <div style={{ transform: `translateY(${startIndex * ROW_HEIGHT_PIXELS}px)` }}>
                {visibleLines.map((line, offset) => (
                  <div key={startIndex + offset} className={`fx-log-line ${classifyLine(line) ?? ''}`}>
                    <span className="fx-code-number">{firstLineNumber + startIndex + offset}</span>
                    <span className="fx-code-text">{line.text || ' '}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
      </div>
      {!isFollowing && lineCount > 0 && (
        <button
          type="button"
          className="fx-button fx-button--small fx-log-jump"
          onClick={() => setIsFollowing(true)}
        >
          <ArrowDown size={12} aria-hidden /> Jump to latest
        </button>
      )}
    </div>
  );
}
