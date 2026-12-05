// FILE: src/components/factory/shared/RewardChips.tsx
// One agent's trial rewards as small chips (0.0 grey, 1.0 green), with an
// accessible summary so the colour is never the only signal.
import type { CSSProperties } from 'react';
import { formatReward } from './factory-format';

export default function RewardChips({
  label, rewards, startIndex = 0,
}: { label: string; rewards: Array<number | null>; startIndex?: number }) {
  if (rewards.length === 0) return <span className="fx-faint">—</span>;
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }} aria-label={`${label}: ${rewards.map(formatReward).join(', ')}`}>
      <span className="fx-faint fx-mono" style={{ fontSize: 11, marginRight: 2 }} aria-hidden>{label}</span>
      {rewards.map((reward, index) => (
        <span key={index} className="fx-reward" data-pass={reward === 1 || undefined} style={{ '--i': startIndex + index } as CSSProperties} aria-hidden>
          {formatReward(reward)}
        </span>
      ))}
    </span>
  );
}
