// FILE: src/components/factory/tasks/TaskValidationCard.tsx
// The task's latest Harbor validation: nop and oracle rewards per trial,
// lint, execution mode and the mutation kill rate when known.
import { CheckCircle2, XCircle } from 'lucide-react';
import type { FactoryTaskDetail } from '@/types/factory';
import RewardChips from '../shared/RewardChips';
import { formatPercent, formatTimeAgo } from '../shared/factory-format';

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, padding: '9px 16px', borderTop: '1px solid var(--fx-border)' }}>
      <span className="fx-muted" style={{ fontSize: 'var(--fx-text-sm)' }}>{label}</span>
      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>{children}</span>
    </div>
  );
}

export default function TaskValidationCard({ task }: { task: FactoryTaskDetail }) {
  const validation = task.latestValidation;
  const isNopZero = !!validation && validation.nopRewards.length > 0 && validation.nopRewards.every((reward) => reward === 0);
  const isOracleOne = !!validation && validation.oracleRewards.length > 0 && validation.oracleRewards.every((reward) => reward === 1);
  const isValid = isNopZero && isOracleOne && !!validation?.lintPassed;
  return (
    <section className="fx-card" aria-labelledby="validation-card-heading">
      <div className="fx-card-header">
        <h2 id="validation-card-heading" className="fx-card-title">Validation</h2>
        {validation && <span className="fx-badge" data-tone={isValid ? 'success' : 'danger'}>{isValid ? 'Valid' : 'Needs attention'}</span>}
      </div>
      {!validation ? (
        <p className="fx-muted fx-card-body" style={{ margin: 0 }}>This task has not been validated yet.</p>
      ) : (
        <>
          <Row label="nop agent (expects 0.0)">
            <RewardChips label="" rewards={validation.nopRewards} />
            {isNopZero ? <CheckCircle2 size={14} style={{ color: 'var(--fx-success)' }} aria-label="as expected" /> : <XCircle size={14} style={{ color: 'var(--fx-danger)' }} aria-label="unexpected" />}
          </Row>
          <Row label="oracle agent (expects 1.0)">
            <RewardChips label="" rewards={validation.oracleRewards} startIndex={validation.nopRewards.length} />
            {isOracleOne ? <CheckCircle2 size={14} style={{ color: 'var(--fx-success)' }} aria-label="as expected" /> : <XCircle size={14} style={{ color: 'var(--fx-danger)' }} aria-label="unexpected" />}
          </Row>
          <Row label="Harbor lint"><span className="fx-badge" data-tone={validation.lintPassed ? 'success' : 'danger'}>{validation.lintPassed ? 'Passed' : 'Failed'}</span></Row>
          <Row label="Execution"><span className="fx-mono" style={{ fontSize: 'var(--fx-text-sm)' }}>{validation.executionMode}</span></Row>
          {validation.validatedAt && <Row label="Validated"><span className="fx-muted">{formatTimeAgo(validation.validatedAt)}</span></Row>}
        </>
      )}
      <Row label="Mutation kill rate"><span className="fx-mono">{formatPercent(task.mutationKillRate)}</span></Row>
    </section>
  );
}
