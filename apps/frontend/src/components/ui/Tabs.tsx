'use client';
// FILE: src/components/ui/Tabs.tsx
// Accessible tabs with underline or pill styling and arrow-key navigation.
import { useId, useLayoutEffect, useRef, useState } from 'react';
import type { ReactNode, CSSProperties } from 'react';
import { RADIUS, TYPE } from '../../theme/tokens';

interface IndicatorGeometry { left: number; width: number }

export interface TabItem { id: string; label: ReactNode; content: ReactNode }

export function Tabs({
  tabs, defaultTabId, onChange, variant = 'underline', compact,
}: {
  tabs: TabItem[];
  defaultTabId?: string;
  onChange?: (id: string) => void;
  variant?: 'underline' | 'pill';
  /** Tighter gap between the tab strip and the panel content. */
  compact?: boolean;
}) {
  const baseId = useId();
  const [active, setActive] = useState(defaultTabId ?? tabs[0]?.id);

  const listRef = useRef<HTMLDivElement>(null);
  const [indicator, setIndicator] = useState<IndicatorGeometry | null>(null);
  // The first placement snaps; only later moves slide.
  const [isIndicatorSettled, setIsIndicatorSettled] = useState(false);
  useLayoutEffect(() => {
    if (!indicator || isIndicatorSettled) return;
    const frameId = requestAnimationFrame(() => setIsIndicatorSettled(true));
    return () => cancelAnimationFrame(frameId);
  }, [indicator, isIndicatorSettled]);

  // The underline is ONE element that slides and stretches between tabs
  // (transform only), re-measured when the strip resizes or wraps.
  useLayoutEffect(() => {
    if (variant !== 'underline') return;
    const list = listRef.current;
    if (!list) return;
    const measure = () => {
      const activeTab = list.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]');
      if (activeTab) setIndicator({ left: activeTab.offsetLeft, width: activeTab.offsetWidth });
    };
    measure();
    if (typeof ResizeObserver === 'undefined') return;
    const observer = new ResizeObserver(measure);
    observer.observe(list);
    return () => observer.disconnect();
  }, [active, variant, tabs.length]);

  const select = (id: string) => { setActive(id); onChange?.(id); };

  const onKeyDown = (e: React.KeyboardEvent, index: number) => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    e.preventDefault();
    const dir = e.key === 'ArrowRight' ? 1 : -1;
    const next = tabs[(index + dir + tabs.length) % tabs.length];
    select(next.id);
    document.getElementById(`${baseId}-tab-${next.id}`)?.focus();
  };

  const tabStyle = (selected: boolean): CSSProperties => {
    const common: CSSProperties = {
      appearance: 'none', border: 'none', background: 'transparent', cursor: 'pointer',
      fontFamily: 'inherit', fontSize: TYPE.base, fontWeight: 500, padding: '8px 12px',
      color: selected ? 'var(--ink)' : 'var(--ink-muted)',
    };
    if (variant === 'pill') {
      return { ...common, borderRadius: RADIUS.pill, background: selected ? 'var(--accent-soft)' : 'transparent', color: selected ? 'var(--accent)' : 'var(--ink-muted)' };
    }
    // The selected underline is drawn by the sliding indicator; the transparent
    // border keeps every tab the same height as before.
    return { ...common, borderBottom: '2px solid transparent', borderRadius: 0 };
  };

  return (
    <div>
      <div ref={listRef} role="tablist" className="ui-tabs-list" style={{ display: 'flex', gap: variant === 'pill' ? 6 : 4, borderBottom: variant === 'underline' ? '1px solid var(--border)' : 'none', flexWrap: 'wrap' }}>
        {tabs.map((t, i) => {
          const selected = t.id === active;
          return (
            <button
              key={t.id}
              id={`${baseId}-tab-${t.id}`}
              role="tab"
              aria-selected={selected}
              aria-controls={`${baseId}-panel-${t.id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => select(t.id)}
              onKeyDown={(e) => onKeyDown(e, i)}
              className="ui-tab"
              style={tabStyle(selected)}
            >
              {t.label}
            </button>
          );
        })}
        {variant === 'underline' && (
          <span
            aria-hidden
            className="ui-tabs-indicator"
            data-settled={isIndicatorSettled || undefined}
            style={{
              opacity: indicator ? 1 : 0,
              transform: indicator ? `translateX(${indicator.left}px) scaleX(${indicator.width})` : undefined,
            }}
          />
        )}
      </div>
      {tabs.map((t) => (
        <div
          key={t.id}
          id={`${baseId}-panel-${t.id}`}
          role="tabpanel"
          aria-labelledby={`${baseId}-tab-${t.id}`}
          hidden={t.id !== active}
          className={t.id === active ? 'ui-tab-panel' : undefined}
          style={{ paddingTop: compact ? 8 : 16, color: 'var(--ink)' }}
        >
          {t.id === active && t.content}
        </div>
      ))}
    </div>
  );
}
