'use client';
// FILE: src/components/factory/overview/OverviewStats.tsx
// Headline evidence numbers, counting up on first view.
import { CountUpNumber } from '@/components/ui/CountUpNumber';
import type { FactoryEvidenceSummary } from '@/types/factory';

function Stat({ label, value, suffix, hint }: { label: string; value: number | null; suffix?: string; hint?: string }) {
  return (
    <div className="fx-card fx-card-body">
      <div className="fx-eyebrow">{label}</div>
      <CountUpNumber value={value} suffix={suffix} className="fx-stat-value" style={{ display: 'block', marginTop: 10 }} />
      {hint && <div className="fx-faint" style={{ fontSize: 'var(--fx-text-xs)', marginTop: 6 }}>{hint}</div>}
    </div>
  );
}

export default function OverviewStats({
  summary, taskCount, categories,
}: { summary: FactoryEvidenceSummary | null; taskCount: number; categories: string[] }) {
  const killPercent = summary?.mutationKillRate != null ? Math.round(summary.mutationKillRate * 100) : null;
  return (
    <section aria-label="Evidence summary" className="fx-grid ui-stagger" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
      <Stat label="Tasks" value={taskCount} hint={summary ? `${summary.totalTasks} in the latest evidence run` : 'generated so far'} />
      <Stat label="Categories" value={categories.length} hint={categories.join(' · ')} />
      <Stat label="Trials per agent" value={summary?.repeatTrials ?? null} hint={summary?.executionMode} />
      <Stat label="Mutation kill rate" value={killPercent} suffix="%" hint={killPercent == null ? 'No mutation report yet' : 'mutants caught by the tests'} />
    </section>
  );
}
