// FILE: src/components/harbor/HarborHero.tsx
// The /harbor headline: what the pipeline is, the repository and commit it
// targets, and a live-looking status chip. Server component — all motion is CSS.

import Link from 'next/link';
import { ArrowRight, GitCommitHorizontal, Container, CalendarClock } from 'lucide-react';
import type { HarborEvidenceReport } from './harbor-evidence-types';

const SHORT_COMMIT_LENGTH = 7;

function formatGeneratedDate(isoTimestamp: string): string {
  const date = new Date(isoTimestamp);
  if (Number.isNaN(date.getTime())) return isoTimestamp;
  return date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
}

export default function HarborHero({ evidence }: { evidence: HarborEvidenceReport | null }) {
  const isAllGreen = !!evidence && evidence.all_lint_passed && evidence.all_nop_zero && evidence.all_oracle_one;
  return (
    <header className="ui-stagger mb-14 flex flex-col items-start gap-5">
      <p className="hm-mono flex items-center gap-3 text-xs uppercase tracking-[0.2em] text-zinc-400">
        <span className="harbor-chip normal-case tracking-normal">
          <span className="harbor-live-dot" data-pending={isAllGreen ? undefined : ''} aria-hidden />
          {isAllGreen ? 'All validations passing' : 'Awaiting validation'}
        </span>
        Track 1 · Harbor 0.25.x
      </p>
      <h1 className="hm-serif max-w-4xl text-5xl leading-[1.02] tracking-tight text-white sm:text-7xl">
        Coding tasks, generated <span className="harbor-gradient-text">and proven.</span>
      </h1>
      <p className="max-w-2xl text-base leading-relaxed text-zinc-400">
        Every task ships with an instruction, a reference patch and a fail-to-pass test suite, then
        runs through Harbor twice: an agent that does nothing must score <strong className="text-zinc-200">0.0</strong>,
        and the oracle patch must score <strong className="text-zinc-200">1.0</strong>. Repeatably.
      </p>
      {evidence && (
        <div className="hm-mono flex flex-wrap gap-2">
          <span className="harbor-chip"><GitCommitHorizontal size={14} aria-hidden />{evidence.foundation_repo} @ {evidence.base_commit.slice(0, SHORT_COMMIT_LENGTH)}</span>
          <span className="harbor-chip"><Container size={14} aria-hidden />{evidence.execution_mode}</span>
          <span className="harbor-chip"><CalendarClock size={14} aria-hidden />{formatGeneratedDate(evidence.generated_at)}</span>
        </div>
      )}
      <Link href="/factory" className="ui-btn m-nudge mt-2 inline-flex items-center gap-2 rounded-full bg-white px-5 py-2.5 text-sm font-medium" data-variant="primary"
        // Inline on purpose: the landing stylesheet colours every .hm-root link, and
        // unlayered CSS beats Tailwind's layered text-* utility.
        style={{ color: '#09090B' }}>
        Open the Task Factory <ArrowRight size={15} className="m-nudge__icon" aria-hidden />
      </Link>
    </header>
  );
}
