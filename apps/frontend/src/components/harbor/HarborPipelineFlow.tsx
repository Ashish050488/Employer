// FILE: src/components/harbor/HarborPipelineFlow.tsx
// The pipeline as a circuit: six stages on one track. The track draws itself,
// each node lights in sequence, then a signal beam loops along it and each
// node ripples as the beam passes. Pure CSS (harbor.css); the stage list is
// static, only the lint/trial verdicts come from the evidence report.

import { GitBranch, Sparkles, ShieldCheck, CircleSlash, Trophy, FileCheck2 } from 'lucide-react';
import type { CSSProperties, ReactNode } from 'react';
import type { HarborEvidenceReport } from './harbor-evidence-types';

interface PipelineStage {
  label: string;
  detail: string;
  icon: ReactNode;
  tone?: 'pass' | 'zero';
}

function buildStages(evidence: HarborEvidenceReport | null): PipelineStage[] {
  const trials = evidence?.repeat_trials ?? 0;
  return [
    { label: 'Foundation', detail: evidence ? `${evidence.foundation_repo} at a pinned release commit` : 'A pinned release commit', icon: <GitBranch size={20} /> },
    { label: 'Generate', detail: 'instruction.md, solution.patch and fail-to-pass tests', icon: <Sparkles size={20} /> },
    { label: 'Harbor lint', detail: evidence?.all_lint_passed ? 'Every task passes lint' : 'Task format checks', icon: <ShieldCheck size={20} />, tone: evidence?.all_lint_passed ? 'pass' : undefined },
    { label: 'nop agent', detail: `Changes nothing, must score 0.0${trials ? ` · ${trials}× trials` : ''}`, icon: <CircleSlash size={20} />, tone: 'zero' },
    { label: 'oracle agent', detail: `Applies the reference patch, must score 1.0${trials ? ` · ${trials}× trials` : ''}`, icon: <Trophy size={20} />, tone: evidence?.all_oracle_one ? 'pass' : undefined },
    { label: 'Evidence', detail: 'evidence.json, rewards for every trial', icon: <FileCheck2 size={20} />, tone: evidence ? 'pass' : undefined },
  ];
}

export default function HarborPipelineFlow({ evidence }: { evidence: HarborEvidenceReport | null }) {
  const stages = buildStages(evidence);
  return (
    <section aria-labelledby="harbor-flow-heading" className="mb-16">
      <h2 id="harbor-flow-heading" className="hm-mono mb-8 text-xs uppercase tracking-[0.2em] text-zinc-400">
        The pipeline
      </h2>
      <div className="relative">
        <div className="harbor-flow__track" aria-hidden>
          <span className="harbor-flow__fill" />
          <span className="harbor-flow__beam" />
        </div>
        <ol className="harbor-flow">
          {stages.map((stage, index) => (
            <li key={stage.label} className="harbor-flow__stage" style={{ '--i': index } as CSSProperties}>
              <span className="harbor-flow__node" data-tone={stage.tone} aria-hidden>{stage.icon}</span>
              <span className="flex flex-col gap-1 md:items-center">
                <span className="harbor-flow__label">{stage.label}</span>
                <span className="harbor-flow__detail">{stage.detail}</span>
              </span>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
