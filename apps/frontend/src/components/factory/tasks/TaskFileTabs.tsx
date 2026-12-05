'use client';
// FILE: src/components/factory/tasks/TaskFileTabs.tsx
// Tabs over the task's files (patch, tests, task.toml, Dockerfile). Panels are
// rendered on the server and passed in, so highlighting costs the browser
// nothing; this component only switches between them. WAI-ARIA tabs with
// arrow-key navigation and one sliding indicator.

import { useId, useLayoutEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';

export interface TaskFileTab { id: string; label: string; content: ReactNode }

export default function TaskFileTabs({ tabs }: { tabs: TaskFileTab[] }) {
  const baseId = useId();
  const [activeId, setActiveId] = useState(tabs[0]?.id);
  const listRef = useRef<HTMLDivElement>(null);
  const [indicator, setIndicator] = useState<{ left: number; width: number } | null>(null);
  const [isSettled, setIsSettled] = useState(false);

  useLayoutEffect(() => {
    const activeTab = listRef.current?.querySelector<HTMLElement>('[aria-selected="true"]');
    if (activeTab) setIndicator({ left: activeTab.offsetLeft, width: activeTab.offsetWidth });
  }, [activeId]);
  useLayoutEffect(() => {
    if (!indicator || isSettled) return;
    const frameId = requestAnimationFrame(() => setIsSettled(true));
    return () => cancelAnimationFrame(frameId);
  }, [indicator, isSettled]);

  const handleKeyDown = (event: React.KeyboardEvent, index: number) => {
    const offsetByKey: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1 };
    let nextIndex: number | null = null;
    if (event.key in offsetByKey) nextIndex = (index + offsetByKey[event.key] + tabs.length) % tabs.length;
    if (event.key === 'Home') nextIndex = 0;
    if (event.key === 'End') nextIndex = tabs.length - 1;
    if (nextIndex === null) return;
    event.preventDefault();
    setActiveId(tabs[nextIndex].id);
    document.getElementById(`${baseId}-tab-${tabs[nextIndex].id}`)?.focus();
  };

  return (
    <div className="fx-card" style={{ overflow: 'hidden' }}>
      <div ref={listRef} role="tablist" aria-label="Task files" className="fx-tabs ui-tabs-list" style={{ padding: '0 6px' }}>
        {tabs.map((tab, index) => (
          <button
            key={tab.id}
            id={`${baseId}-tab-${tab.id}`}
            type="button"
            role="tab"
            aria-selected={tab.id === activeId}
            aria-controls={`${baseId}-panel-${tab.id}`}
            tabIndex={tab.id === activeId ? 0 : -1}
            className="fx-tab"
            onClick={() => setActiveId(tab.id)}
            onKeyDown={(event) => handleKeyDown(event, index)}
          >
            {tab.label}
          </button>
        ))}
        <span
          aria-hidden
          className="ui-tabs-indicator"
          data-settled={isSettled || undefined}
          style={{ opacity: indicator ? 1 : 0, transform: indicator ? `translateX(${indicator.left}px) scaleX(${indicator.width})` : undefined }}
        />
      </div>
      {tabs.map((tab) => (
        <div
          key={tab.id}
          id={`${baseId}-panel-${tab.id}`}
          role="tabpanel"
          aria-labelledby={`${baseId}-tab-${tab.id}`}
          hidden={tab.id !== activeId}
          className={tab.id === activeId ? 'ui-tab-panel' : undefined}
        >
          {tab.content}
        </div>
      ))}
    </div>
  );
}
