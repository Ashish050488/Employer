'use client';
// FILE: src/components/factory/runs/NewRunForm.tsx
// Start a run. Fields appear only for the kinds that take them. Errors are
// specific: 409 (that run is already going — link to it), 429 (queue full,
// with a live Retry-After countdown), 401/403 (server token), offline (service down).
// The bearer token is added by the /api/factory route handler on the server.

import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState } from 'react';
import type { FormEvent } from 'react';
import { Play } from 'lucide-react';
import { createFactoryRun, FactoryApiError } from '@/api/factory-api';
import { useToast } from '@/components/ui/Toast';
import { Spinner } from '@/components/ui/Spinner';
import type { FactoryGenerationMode, FactoryRunKind } from '@/types/factory';
import {
  COUNT_MAXIMUM, COUNT_MINIMUM, KIND_TAKES_COUNT, KIND_TAKES_REPEAT, REPEAT_MAXIMUM, REPEAT_MINIMUM, RUN_KIND_OPTIONS,
  toCreateRunRequest, validateRunForm,
} from './run-form-rules';
import type { RunFormErrors, RunFormValues } from './run-form-rules';
import { useRetryCountdown } from './useRetryCountdown';

interface SubmitProblem { tone: 'warning' | 'danger'; message: string; showRunsLink?: boolean; existingRunId?: string }

const GENERATOR_LABELS: Record<FactoryGenerationMode, string> = { auto: 'Auto', blueprint: 'Blueprint', llm: 'LLM' };

function describeError(error: unknown): SubmitProblem {
  if (!(error instanceof FactoryApiError)) return { tone: 'danger', message: 'Something went wrong starting the run.' };
  if (error.isOffline) return { tone: 'danger', message: 'The Task Factory service is offline. Start it, then try again.' };
  if (error.status === 409) {
    const message = error.code === 'IDEMPOTENCY_KEY_REUSED' ? 'This request was already submitted.' : 'An identical run is already queued or running.';
    return { tone: 'warning', message, showRunsLink: true, existingRunId: error.existingRunId };
  }
  if (error.status === 429) return { tone: 'warning', message: error.code === 'RATE_LIMITED' ? 'Too many runs started from here.' : 'The run queue is full.' };
  if (error.status === 401 || error.status === 403) return { tone: 'danger', message: 'The service rejected the request. Check FACTORY_API_TOKEN on the dashboard server.' };
  if (error.status === 422 || error.status === 400) return { tone: 'danger', message: error.message };
  return { tone: 'danger', message: error.message };
}

export default function NewRunForm() {
  const router = useRouter();
  const { showToast } = useToast();
  const [values, setValues] = useState<RunFormValues>({ kind: 'generate', count: '3', mode: 'auto', repeat: '2' });
  const [errors, setErrors] = useState<RunFormErrors>({});
  const [problem, setProblem] = useState<SubmitProblem | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [retrySeconds, setRetrySeconds] = useRetryCountdown();

  const update = (changes: Partial<RunFormValues>) => {
    setValues((previous) => ({ ...previous, ...changes }));
    setErrors({});
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const nextErrors = validateRunForm(values);
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0 || retrySeconds > 0) return;
    setIsSubmitting(true);
    setProblem(null);
    try {
      const run = await createFactoryRun(toCreateRunRequest(values));
      showToast('success', `Run ${run.runId.slice(0, 8)} queued`);
      router.push(`/factory/runs/${encodeURIComponent(run.runId)}`);
    } catch (error) {
      setProblem(describeError(error));
      if (error instanceof FactoryApiError && error.status === 429) setRetrySeconds(error.retryAfterSeconds ?? 30);
      setIsSubmitting(false);
    }
  };

  const selectedKind = RUN_KIND_OPTIONS.find((option) => option.value === values.kind)!;
  return (
    <form className="fx-card" onSubmit={handleSubmit} noValidate style={{ maxWidth: 640 }}>
      <div className="fx-card-body" style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
        <fieldset className="fx-field" style={{ border: 0, padding: 0, margin: 0 }}>
          <legend className="fx-label" style={{ marginBottom: 6 }}>Kind</legend>
          <div className="fx-segmented" role="radiogroup" aria-label="Run kind">
            {RUN_KIND_OPTIONS.map((option) => (
              <button key={option.value} type="button" role="radio" aria-checked={values.kind === option.value} className="fx-segment" onClick={() => update({ kind: option.value as FactoryRunKind })}>
                {option.label}
              </button>
            ))}
          </div>
          <span className="fx-hint" aria-live="polite">{selectedKind.description}</span>
        </fieldset>

        {KIND_TAKES_COUNT[values.kind] && (
          <div className="fx-grid ui-fade" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 16 }}>
            <div className="fx-field">
              <label className="fx-label" htmlFor="run-count">Tasks to generate</label>
              <input id="run-count" className="fx-input" inputMode="numeric" value={values.count} onChange={(event) => update({ count: event.target.value })} aria-invalid={!!errors.count} aria-describedby="run-count-hint" />
              <span id="run-count-hint" className={errors.count ? 'fx-error-text' : 'fx-hint'}>{errors.count ?? `${COUNT_MINIMUM}–${COUNT_MAXIMUM}`}</span>
            </div>
            <fieldset className="fx-field" style={{ border: 0, padding: 0, margin: 0 }}>
              <legend className="fx-label" style={{ marginBottom: 6 }}>Generator</legend>
              <div className="fx-segmented" role="radiogroup" aria-label="Generator mode">
                {(['auto', 'blueprint', 'llm'] as FactoryGenerationMode[]).map((mode) => (
                  <button key={mode} type="button" role="radio" aria-checked={values.mode === mode} className="fx-segment" onClick={() => update({ mode })}>{GENERATOR_LABELS[mode]}</button>
                ))}
              </div>
            </fieldset>
          </div>
        )}

        {KIND_TAKES_REPEAT[values.kind] && (
          <div className="fx-field ui-fade" style={{ maxWidth: 200 }}>
            <label className="fx-label" htmlFor="run-repeat">Trials per agent</label>
            <input id="run-repeat" className="fx-input" inputMode="numeric" value={values.repeat} onChange={(event) => update({ repeat: event.target.value })} aria-invalid={!!errors.repeat} aria-describedby="run-repeat-hint" />
            <span id="run-repeat-hint" className={errors.repeat ? 'fx-error-text' : 'fx-hint'}>{errors.repeat ?? `${REPEAT_MINIMUM}–${REPEAT_MAXIMUM} repeats of nop and oracle`}</span>
          </div>
        )}

        {problem && (
          <div className="fx-banner" data-tone={problem.tone} role="alert">
            <span>
              {problem.message}
              {retrySeconds > 0 && <> Retry in <strong className="fx-mono">{retrySeconds}s</strong>.</>}
              {problem.showRunsLink && (problem.existingRunId
                ? <> <Link href={`/factory/runs/${encodeURIComponent(problem.existingRunId)}`} className="fx-row-link" style={{ textDecoration: 'underline' }}>Open that run</Link></>
                : <> <Link href="/factory/runs" className="fx-row-link" style={{ textDecoration: 'underline' }}>View runs</Link></>)}
            </span>
          </div>
        )}
      </div>
      <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, padding: '12px 16px', borderTop: '1px solid var(--fx-border)' }}>
        <Link href="/factory/runs" className="fx-button fx-button--ghost">Cancel</Link>
        <button type="submit" className="fx-button fx-button--primary" disabled={isSubmitting || retrySeconds > 0}>
          {isSubmitting ? <Spinner size={13} /> : <Play size={14} aria-hidden />}
          {retrySeconds > 0 ? `Retry in ${retrySeconds}s` : isSubmitting ? 'Starting…' : 'Start run'}
        </button>
      </div>
    </form>
  );
}
