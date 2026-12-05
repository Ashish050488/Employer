// FILE: src/components/harbor/harbor-evidence-types.ts
// Shapes of apps/harbor-pipeline/evidence/evidence.json and of one generated
// task folder, as the /harbor page reads them. Field names mirror the JSON
// written by the Python pipeline (snake_case), so they are kept verbatim.

export interface HarborTrialRun {
  agent: string;
  trial_index: number;
  reward: number | null;
  regression_passed: boolean | null;
  feature_passed: number | null;
  feature_total: number | null;
  passed_expectation: boolean;
  mode: string;
}

export interface HarborTaskEvidence {
  slug: string;
  base_commit: string;
  category: string;
  difficulty: string;
  lint_passed: boolean;
  lint_errors: string[];
  nop_runs: HarborTrialRun[];
  oracle_runs: HarborTrialRun[];
  repeatable_nop_zero: boolean;
  repeatable_oracle_one: boolean;
}

export interface HarborEvidenceReport {
  generated_at: string;
  foundation_repo: string;
  base_commit: string;
  execution_mode: string;
  docker_available: boolean;
  repeat_trials: number;
  total_tasks: number;
  distinct_categories: string[];
  all_lint_passed: boolean;
  all_nop_zero: boolean;
  all_oracle_one: boolean;
  tasks: HarborTaskEvidence[];
}

export interface HarborLoadedTask {
  slug: string;
  instruction: string;
  patch: string;
  taskToml: string;
  failToPass: string[];
  passToPassCount: number;
  metadata: HarborTaskMetadata;
  evidence?: HarborTaskEvidence;
  mutation?: HarborMutationScore;
}

/** Fields read from a task's task.toml ([metadata] / [task]). */
export interface HarborTaskMetadata {
  description: string;
  category: string;
  difficulty: string;
  generatorMode: string;
  releaseTag: string;
}

/** Mutation testing result for one task: how many mutants the tests killed. */
export interface HarborMutationScore {
  killed: number;
  total: number;
  /** 0..1 */
  killRate: number;
}

/** Normalised view of evidence/mutation-report.json (optional file). */
export interface HarborMutationReport {
  overall: HarborMutationScore | null;
  bySlug: Record<string, HarborMutationScore>;
}
