// FILE: src/components/factory/runs/run-form-rules.ts
// Which fields each run kind takes, their limits, and validation. Pure, so
// the form and its tests share one definition.
import type { FactoryCreateRunRequest, FactoryGenerationMode, FactoryRunKind } from '@/types/factory';

export const COUNT_MINIMUM = 1;
// The service accepts 1-20 (CreateRunRequest.count).
export const COUNT_MAXIMUM = 20;
export const REPEAT_MINIMUM = 1;
export const REPEAT_MAXIMUM = 5;

export const RUN_KIND_OPTIONS: Array<{ value: FactoryRunKind; label: string; description: string }> = [
  { value: 'generate', label: 'Generate', description: 'Create new tasks from the pinned repository.' },
  { value: 'validate', label: 'Validate', description: 'Run nop and oracle agents through Harbor on every task.' },
  { value: 'mutate', label: 'Mutate', description: 'Mutation-test each task’s tests to measure their strength.' },
  { value: 'run-all', label: 'Run all', description: 'Generate, then validate and mutation-test the new tasks.' },
];

export const KIND_TAKES_COUNT: Record<FactoryRunKind, boolean> = { generate: true, validate: false, mutate: false, 'run-all': true };
export const KIND_TAKES_REPEAT: Record<FactoryRunKind, boolean> = { generate: false, validate: true, mutate: false, 'run-all': true };

export interface RunFormValues { kind: FactoryRunKind; count: string; mode: FactoryGenerationMode; repeat: string }
export type RunFormErrors = Partial<Record<'count' | 'repeat', string>>;

function validateInteger(text: string, minimum: number, maximum: number, label: string): string | undefined {
  if (!/^\d+$/.test(text.trim())) return `${label} must be a whole number.`;
  const value = Number(text);
  if (value < minimum || value > maximum) return `${label} must be between ${minimum} and ${maximum}.`;
  return undefined;
}

export function validateRunForm(values: RunFormValues): RunFormErrors {
  const errors: RunFormErrors = {};
  if (KIND_TAKES_COUNT[values.kind]) errors.count = validateInteger(values.count, COUNT_MINIMUM, COUNT_MAXIMUM, 'Count');
  if (KIND_TAKES_REPEAT[values.kind]) errors.repeat = validateInteger(values.repeat, REPEAT_MINIMUM, REPEAT_MAXIMUM, 'Repeat');
  return Object.fromEntries(Object.entries(errors).filter(([, message]) => message)) as RunFormErrors;
}

export function toCreateRunRequest(values: RunFormValues): FactoryCreateRunRequest {
  return {
    kind: values.kind,
    ...(KIND_TAKES_COUNT[values.kind] ? { count: Number(values.count), mode: values.mode } : {}),
    ...(KIND_TAKES_REPEAT[values.kind] ? { repeat: Number(values.repeat) } : {}),
  };
}
