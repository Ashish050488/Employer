// FILE: src/components/factory/tasks/TaskCard.tsx
// One task in the catalog: category, difficulty and generator labels, the
// title and description, test counts, and nop/oracle reward chips. Works in
// both server and client trees (no hooks).
import Link from 'next/link';
import { memo } from 'react';
import { Bot, Cpu, FlaskConical } from 'lucide-react';
import type { FactoryTaskSummary } from '@/types/factory';
import RewardChips from '../shared/RewardChips';
import { formatPercent } from '../shared/factory-format';

function TaskCard({ task }: { task: FactoryTaskSummary }) {
  const validation = task.latestValidation;
  const isLlm = task.generatorMode.toLowerCase() === 'llm';
  return (
    <Link href={`/factory/tasks/${encodeURIComponent(task.taskSlug)}`} className="fx-card fx-card-link" data-category={task.category} style={{ padding: 16, display: 'flex', flexDirection: 'column', gap: 10, height: '100%' }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
        <span className="fx-badge" data-category={task.category}>{task.category}</span>
        <span className="fx-badge">{task.difficulty}</span>
        <span className="fx-badge">{isLlm ? <Bot size={11} aria-hidden /> : <Cpu size={11} aria-hidden />}{task.generatorMode}</span>
      </div>
      <div style={{ minWidth: 0 }}>
        <div className="fx-mono" style={{ fontWeight: 600, fontSize: 'var(--fx-text-sm)', overflowWrap: 'anywhere' }}>{task.taskSlug}</div>
        {(task.title || task.description) && (
          <p className="fx-muted" style={{ margin: '4px 0 0', fontSize: 'var(--fx-text-sm)', display: '-webkit-box', WebkitLineClamp: 2, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
            {task.description || task.title}
          </p>
        )}
      </div>
      <div style={{ marginTop: 'auto', display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 8, paddingTop: 10, borderTop: '1px solid var(--fx-border)' }}>
        <span className="fx-faint fx-mono" style={{ fontSize: 11 }}>{task.failToPassCount} f2p · {task.passToPassCount} p2p</span>
        {validation ? (
          <span style={{ display: 'inline-flex', gap: 10, flexWrap: 'wrap' }}>
            <RewardChips label="nop" rewards={validation.nopRewards} />
            <RewardChips label="oracle" rewards={validation.oracleRewards} startIndex={validation.nopRewards.length} />
          </span>
        ) : <span className="fx-badge">Not validated</span>}
        {task.mutationKillRate != null && (
          <span className="fx-badge" data-tone="success" title="Mutation kill rate"><FlaskConical size={11} aria-hidden />{formatPercent(task.mutationKillRate)}</span>
        )}
      </div>
    </Link>
  );
}

export default memo(TaskCard);
