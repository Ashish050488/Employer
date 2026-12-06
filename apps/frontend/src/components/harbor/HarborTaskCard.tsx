// FILE: src/components/harbor/HarborTaskCard.tsx
// One generated task: its labels (category, difficulty, generator mode), what
// it asks for, the nop-versus-oracle reward evidence, an optional mutation
// kill rate, and the raw artefacts behind native <details> accordions.

import { ChevronRight, Cpu, FlaskConical, Bot } from 'lucide-react';
import type { CSSProperties, ReactNode } from 'react';
import type { HarborLoadedTask } from './harbor-evidence-types';
import HarborRewardRow from './HarborRewardRow';
import HarborPatchView from './HarborPatchView';

function GeneratorBadge({ mode }: { mode: string }) {
  const isLlm = mode.toLowerCase() === 'llm';
  const Icon = isLlm ? Bot : Cpu;
  return (
    <span className="harbor-chip hm-mono" title="How this task was generated">
      <Icon size={13} aria-hidden /> {isLlm ? 'LLM-generated' : `${mode || 'blueprint'} generator`}
    </span>
  );
}

function MutationMeter({ killRate, killed, total }: { killRate: number; killed: number; total: number }) {
  const percent = Math.round(killRate * 100);
  return (
    <div className="mt-4 border-t border-zinc-800 pt-4">
      <div className="flex items-center justify-between text-xs">
        <span className="hm-mono flex items-center gap-1.5 text-zinc-200"><FlaskConical size={13} aria-hidden /> mutation kill rate</span>
        <span className="hm-mono text-[#4ADE80]">{percent}%</span>
      </div>
      <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-zinc-800" role="meter" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100} aria-label="Mutation kill rate">
        <div className="harbor-meter-fill h-full rounded-full" style={{ '--meter-scale': killRate } as CSSProperties} />
      </div>
      {total > 0 && <p className="mt-1.5 text-[11px] text-zinc-500">{killed} of {total} mutants killed by the tests</p>}
    </div>
  );
}

function ArtefactDetails({ title, isOpen, children }: { title: string; isOpen?: boolean; children: ReactNode }) {
  return (
    <details className="harbor-details" open={isOpen}>
      <summary className="hm-mono text-xs font-medium text-zinc-300">
        <ChevronRight size={14} className="ui-chevron" aria-hidden /> {title}
      </summary>
      <div>{children}</div>
    </details>
  );
}

export default function HarborTaskCard({ task, index }: { task: HarborLoadedTask; index: number }) {
  const { metadata, evidence } = task;
  const category = metadata.category || evidence?.category || 'task';
  const difficulty = metadata.difficulty || evidence?.difficulty || 'medium';
  const nopRuns = evidence?.nop_runs ?? [];
  return (
    <article className="harbor-card" aria-labelledby={`harbor-task-${task.slug}`}>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="hm-mono text-xs text-zinc-500">{String(index + 1).padStart(2, '0')}</span>
            <span className="harbor-chip hm-mono" data-category={category}>{category} · {difficulty}</span>
            <GeneratorBadge mode={metadata.generatorMode} />
            {metadata.releaseTag && <span className="harbor-chip hm-mono">click {metadata.releaseTag}</span>}
          </div>
          <h3 id={`harbor-task-${task.slug}`} className="hm-mono mt-3 text-lg text-white">{task.slug}</h3>
          {metadata.description && <p className="mt-2 max-w-2xl text-sm leading-relaxed text-zinc-400">{metadata.description}</p>}
          <p className="hm-mono mt-3 text-xs text-zinc-500">
            {task.failToPass.length} fail-to-pass · {task.passToPassCount} regression tests
          </p>
        </div>
        <div className="rounded-2xl border border-zinc-800 bg-black/30 p-4">
          {evidence ? (
            <div className="flex flex-col gap-3">
              <HarborRewardRow agentLabel="nop" expectation="0.0" runs={nopRuns} />
              <HarborRewardRow agentLabel="oracle" expectation="1.0" runs={evidence.oracle_runs} startIndex={nopRuns.length} />
            </div>
          ) : (
            <p className="text-xs text-zinc-500">No trial evidence for this task yet.</p>
          )}
          {task.mutation && <MutationMeter {...task.mutation} />}
        </div>
      </div>

      <div className="mt-6 grid items-start gap-3 md:grid-cols-2">
        <ArtefactDetails title="instruction.md" isOpen>
          <pre className="harbor-code whitespace-pre-wrap text-zinc-300">{task.instruction}</pre>
        </ArtefactDetails>
        <ArtefactDetails title="solution/solution.patch">
          <HarborPatchView patch={task.patch} />
        </ArtefactDetails>
        <ArtefactDetails title={`tests/fail_to_pass.json (${task.failToPass.length})`}>
          <ul className="harbor-code hm-mono flex flex-col gap-1.5 text-zinc-300">
            {task.failToPass.map((testId) => (
              <li key={testId} className="flex gap-2"><span className="text-[#4ADE80]" aria-hidden>●</span><span className="break-all">{testId}</span></li>
            ))}
          </ul>
        </ArtefactDetails>
        <ArtefactDetails title="task.toml">
          <pre className="harbor-code hm-mono whitespace-pre text-zinc-400">{task.taskToml}</pre>
        </ArtefactDetails>
      </div>
    </article>
  );
}
