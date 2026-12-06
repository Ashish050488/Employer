'use client';
// FILE: src/components/factory/overview/OverviewStats.tsx
// Headline evidence numbers, counting up on first view. Each tile carries a
// tinted icon; the categories tile shows one swatch per category and the
// kill-rate tile a meter, so the colour encodes the figure beside it.
import type { ReactNode } from 'react';
import { Boxes, FlaskConical, Repeat, Shapes } from 'lucide-react';
import { CountUpNumber } from '@/components/ui/CountUpNumber';
import type { FactoryEvidenceSummary } from '@/types/factory';

function Stat({
  label, value, suffix, hint, icon, tone, children,
}: { label: string; value: number | null; suffix?: string; hint?: string; icon: ReactNode; tone?: 'success'; children?: ReactNode }) {
  return (
    <div className="fx-card fx-card-body fx-stat" data-tone={tone}>
      <div className="fx-stat-head">
        <div className="fx-eyebrow">{label}</div>
        <span className="fx-stat-icon" aria-hidden>{icon}</span>
      </div>
      <CountUpNumber value={value} suffix={suffix} className="fx-stat-value" style={{ display: 'block', marginTop: 6 }} />
      {children}
      {hint && <div className="fx-faint" style={{ fontSize: 'var(--fx-text-xs)', marginTop: 8 }}>{hint}</div>}
    </div>
  );
}

export default function OverviewStats({
  summary, taskCount, categories,
}: { summary: FactoryEvidenceSummary | null; taskCount: number; categories: string[] }) {
  const killPercent = summary?.mutationKillRate != null ? Math.round(summary.mutationKillRate * 100) : null;
  return (
    <section aria-label="Evidence summary" className="fx-grid ui-stagger" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
      <Stat label="Tasks" value={taskCount} icon={<Boxes size={15} />} hint={summary ? `${summary.totalTasks} in the latest evidence run` : 'generated so far'} />
      <Stat label="Categories" value={categories.length} icon={<Shapes size={15} />} hint={categories.join(' · ')}>
        {categories.length > 0 && (
          <span className="fx-stat-meter" aria-hidden>
            {categories.map((category) => <span key={category} data-category={category} title={category} />)}
          </span>
        )}
      </Stat>
      <Stat label="Trials per agent" value={summary?.repeatTrials ?? null} icon={<Repeat size={15} />} hint={summary?.executionMode} />
      <Stat label="Mutation kill rate" value={killPercent} suffix="%" icon={<FlaskConical size={15} />} tone="success" hint={killPercent == null ? 'No mutation report yet' : 'mutants caught by the tests'}>
        {killPercent != null && (
          <span className="fx-stat-bar" aria-hidden style={{ display: 'block' }}>
            <span className="fx-bar-draw" style={{ transform: `scaleX(${killPercent / 100})` }} />
          </span>
        )}
      </Stat>
    </section>
  );
}
