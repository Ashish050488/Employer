// FILE: src/components/factory/overview/CategoryBreakdown.tsx
// Tasks per category as proportional bars (transform-scaled, so they draw in).
import Link from 'next/link';
import type { CSSProperties } from 'react';
import type { FactoryTaskSummary } from '@/types/factory';

export default function CategoryBreakdown({ tasks }: { tasks: FactoryTaskSummary[] }) {
  const countByCategory = new Map<string, number>();
  for (const task of tasks) countByCategory.set(task.category, (countByCategory.get(task.category) ?? 0) + 1);
  const rows = [...countByCategory.entries()].sort((first, second) => second[1] - first[1]);
  const maximum = Math.max(1, ...rows.map(([, count]) => count));
  return (
    <section className="fx-card" aria-labelledby="category-heading">
      <div className="fx-card-header"><h2 id="category-heading" className="fx-card-title">Categories</h2></div>
      <div className="fx-card-body" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {rows.length === 0 && <p className="fx-muted" style={{ margin: 0 }}>No tasks yet.</p>}
        {rows.map(([category, count], index) => (
          <Link key={category} href={`/factory/tasks?category=${encodeURIComponent(category)}`} className="fx-row-link" data-category={category} style={{ display: 'grid', gridTemplateColumns: '112px 1fr 28px', alignItems: 'center', gap: 10 }}>
            <span className="fx-mono" style={{ fontSize: 'var(--fx-text-sm)', display: 'inline-flex', alignItems: 'center', gap: 8 }}>
              <span className="fx-dot" style={{ color: 'var(--cat)' }} aria-hidden />{category}
            </span>
            <span className="fx-progress" aria-hidden>
              <span className="fx-progress-fill fx-bar-draw" data-category={category} style={{ display: 'block', transform: `scaleX(${count / maximum})`, '--i': index } as CSSProperties} />
            </span>
            <span className="fx-mono fx-muted" style={{ textAlign: 'right' }}>{count}</span>
          </Link>
        ))}
      </div>
    </section>
  );
}
