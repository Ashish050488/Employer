'use client';
// FILE: src/components/harbor/HarborStatTiles.tsx
// Headline numbers for the run, counting up as they scroll into view, then a
// strip of pass/fail verdicts. The mutation tile only appears when
// evidence/mutation-report.json exists.

import { CheckCircle2, XCircle } from 'lucide-react';
import { CountUpNumber } from '@/components/ui/CountUpNumber';

export interface HarborStatSummary {
  taskCount: number;
  categoryCount: number;
  failToPassCount: number;
  passToPassCount: number;
  trialCount: number;
  /** 0..100, or null when there is no mutation report. */
  mutationKillPercent: number | null;
  mutationKilled: number | null;
  mutationTotal: number | null;
}

export interface HarborVerdict {
  label: string;
  isPassing: boolean;
}

function StatTile({ value, suffix, label, hint }: { value: number; suffix?: string; label: string; hint?: string }) {
  return (
    <div className="harbor-tile">
      <CountUpNumber value={value} suffix={suffix} className="hm-serif harbor-tile__value" durationMilliseconds={1100} />
      <p className="hm-mono mt-3 text-[11px] uppercase tracking-[0.14em] text-zinc-400">{label}</p>
      {hint && <p className="mt-1 text-xs text-zinc-500">{hint}</p>}
    </div>
  );
}

export default function HarborStatTiles({ summary, verdicts }: { summary: HarborStatSummary; verdicts: HarborVerdict[] }) {
  const hasMutation = summary.mutationKillPercent != null;
  return (
    <section aria-label="Run summary" className="mb-12">
      <div className={`ui-stagger grid gap-3 sm:grid-cols-2 ${hasMutation ? 'lg:grid-cols-6' : 'lg:grid-cols-5'}`}>
        <StatTile value={summary.taskCount} label="Tasks generated" />
        <StatTile value={summary.categoryCount} label="Categories" />
        <StatTile value={summary.failToPassCount} label="Fail-to-pass tests" />
        <StatTile value={summary.passToPassCount} label="Regression tests" />
        <StatTile value={summary.trialCount} label="Harbor trials" />
        {hasMutation && (
          <StatTile
            value={summary.mutationKillPercent ?? 0}
            suffix="%"
            label="Mutation kill rate"
            hint={summary.mutationTotal ? `${summary.mutationKilled} of ${summary.mutationTotal} mutants killed` : undefined}
          />
        )}
      </div>
      <ul className="ui-stagger mt-4 flex flex-wrap gap-2">
        {verdicts.map((verdict) => (
          <li key={verdict.label} className="harbor-chip hm-mono" data-passing={verdict.isPassing}>
            {verdict.isPassing
              ? <CheckCircle2 size={14} className="text-[#4ADE80]" aria-hidden />
              : <XCircle size={14} className="text-red-400" aria-hidden />}
            {verdict.label}
            <span className="sr-only">{verdict.isPassing ? 'passed' : 'failed'}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}
