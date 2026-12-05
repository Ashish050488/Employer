// FILE: src/components/harbor/HarborRewardRow.tsx
// One agent's trials as a row of reward badges: grey 0.0 for the nop agent,
// green 1.0 (with a one-time sheen) for the oracle. Badges pop in one after
// another once the card has landed; `startIndex` continues the sequence
// across rows so nop then oracle reads as one cascade.

import type { CSSProperties } from 'react';
import type { HarborTrialRun } from './harbor-evidence-types';

function formatReward(reward: number | null): string {
  return reward == null ? '—' : reward.toFixed(1);
}

export default function HarborRewardRow({
  agentLabel, expectation, runs, startIndex = 0,
}: {
  agentLabel: string;
  expectation: string;
  runs: HarborTrialRun[];
  startIndex?: number;
}) {
  const isAllExpected = runs.length > 0 && runs.every((run) => run.passed_expectation);
  return (
    <div className="flex items-center justify-between gap-4">
      <div className="min-w-0">
        <p className="hm-mono text-xs text-zinc-200">{agentLabel}</p>
        <p className="text-[11px] text-zinc-500">expects {expectation}</p>
      </div>
      <div className="hm-mono flex items-center gap-1.5" aria-label={`${agentLabel} rewards: ${runs.map((run) => formatReward(run.reward)).join(', ')}`}>
        {runs.map((run, index) => (
          <span
            key={run.trial_index}
            className={`harbor-reward ${run.reward === 1 ? 'harbor-reward--pass' : 'harbor-reward--zero'}`}
            style={{ '--i': startIndex + index } as CSSProperties}
            title={`Trial ${run.trial_index} · ${run.mode}`}
          >
            {formatReward(run.reward)}
          </span>
        ))}
        <span
          className={`ml-1 text-[11px] ${isAllExpected ? 'text-[#4ADE80]' : 'text-red-400'}`}
          aria-label={isAllExpected ? 'matches expectation' : 'does not match expectation'}
        >
          {isAllExpected ? '✓' : '✗'}
        </span>
      </div>
    </div>
  );
}
