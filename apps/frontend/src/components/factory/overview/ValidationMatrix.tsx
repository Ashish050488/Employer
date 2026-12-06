// FILE: src/components/factory/overview/ValidationMatrix.tsx
// The pass/fail checks that make a task trustworthy, one row each.
import { CheckCircle2, CircleDashed, XCircle } from 'lucide-react';
import type { FactoryEvidenceSummary } from '@/types/factory';

interface Check { label: string; detail: string; isPassing: boolean | null; unknownLabel?: string }

const DOCKER_EXECUTION_MODE = 'harbor-docker';

/** Evidence from a local run is not a failed Docker check: Docker simply has not run yet. */
function buildDockerCheck(summary: FactoryEvidenceSummary | null): Check {
  const executionMode = summary?.executionMode;
  if (executionMode === DOCKER_EXECUTION_MODE) {
    return { label: 'Docker execution', detail: 'Validated by harbor run inside Docker.', isPassing: true };
  }
  return {
    label: 'Docker execution',
    detail: executionMode ? `Not yet run in Docker (latest evidence: ${executionMode}).` : 'Execution environment',
    isPassing: null,
    unknownLabel: 'Pending',
  };
}

function buildChecks(summary: FactoryEvidenceSummary | null): Check[] {
  return [
    { label: 'nop agent scores 0.0', detail: 'An agent that changes nothing must fail every task.', isPassing: summary?.allNopZero ?? null },
    { label: 'oracle agent scores 1.0', detail: 'The reference patch must pass every task.', isPassing: summary?.allOracleOne ?? null },
    { label: 'Harbor lint', detail: 'Task format and metadata checks.', isPassing: summary?.allLintPassed ?? null },
    buildDockerCheck(summary),
  ];
}

export default function ValidationMatrix({ summary }: { summary: FactoryEvidenceSummary | null }) {
  return (
    <section className="fx-card" aria-labelledby="validation-heading">
      <div className="fx-card-header"><h2 id="validation-heading" className="fx-card-title">Validation</h2></div>
      <ul className="ui-stagger" style={{ listStyle: 'none', margin: 0, padding: '4px 0' }}>
        {buildChecks(summary).map((check) => (
          <li key={check.label} style={{ display: 'flex', alignItems: 'flex-start', gap: 10, padding: '10px 16px' }}>
            <span className="fx-status-icon" data-tone={check.isPassing === null ? undefined : check.isPassing ? 'success' : 'danger'} aria-hidden>
              {check.isPassing === null ? <CircleDashed size={15} /> : check.isPassing ? <CheckCircle2 size={15} /> : <XCircle size={15} />}
            </span>
            <div style={{ minWidth: 0, flex: 1 }}>
              <div style={{ fontWeight: 500 }}>{check.label}</div>
              <div className="fx-muted" style={{ fontSize: 'var(--fx-text-sm)' }}>{check.detail}</div>
            </div>
            <span className="fx-badge" data-tone={check.isPassing === null ? undefined : check.isPassing ? 'success' : 'danger'}>
              {check.isPassing === null ? (check.unknownLabel ?? 'Unknown') : check.isPassing ? 'Pass' : 'Fail'}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}
