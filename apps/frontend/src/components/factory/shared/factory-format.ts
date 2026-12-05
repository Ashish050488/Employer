// FILE: src/components/factory/shared/factory-format.ts
// Display formatting shared by the Task Factory screens.

const SECOND_MILLISECONDS = 1000;
const MINUTE_SECONDS = 60;
const HOUR_SECONDS = 3600;
const DAY_SECONDS = 86400;

export function formatDuration(durationMilliseconds: number | null | undefined): string {
  if (durationMilliseconds == null || durationMilliseconds < 0) return '—';
  const totalSeconds = Math.round(durationMilliseconds / SECOND_MILLISECONDS);
  if (totalSeconds < MINUTE_SECONDS) return `${totalSeconds}s`;
  const minutes = Math.floor(totalSeconds / MINUTE_SECONDS);
  const seconds = totalSeconds % MINUTE_SECONDS;
  if (minutes < MINUTE_SECONDS) return `${minutes}m ${String(seconds).padStart(2, '0')}s`;
  return `${Math.floor(minutes / MINUTE_SECONDS)}h ${minutes % MINUTE_SECONDS}m`;
}

export function formatTimeAgo(isoTimestamp: string | null | undefined, now: Date = new Date()): string {
  if (!isoTimestamp) return '—';
  const time = new Date(isoTimestamp).getTime();
  if (Number.isNaN(time)) return '—';
  const elapsedSeconds = Math.max(0, Math.round((now.getTime() - time) / SECOND_MILLISECONDS));
  if (elapsedSeconds < MINUTE_SECONDS) return 'just now';
  if (elapsedSeconds < HOUR_SECONDS) return `${Math.floor(elapsedSeconds / MINUTE_SECONDS)}m ago`;
  if (elapsedSeconds < DAY_SECONDS) return `${Math.floor(elapsedSeconds / HOUR_SECONDS)}h ago`;
  return `${Math.floor(elapsedSeconds / DAY_SECONDS)}d ago`;
}

export function formatPercent(fraction: number | null | undefined): string {
  return fraction == null ? '—' : `${Math.round(fraction * 100)}%`;
}

export function formatReward(reward: number | null): string {
  return reward == null ? '—' : reward.toFixed(1);
}

export function shortCommit(commit: string | null | undefined): string {
  return commit ? commit.slice(0, 7) : '—';
}
