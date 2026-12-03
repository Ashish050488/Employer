// FILE: admin/flags/parts/flag-copy.ts
// Plain-language copy for each flag. `whenOff` states exactly what stops AND
// what keeps working — someone reaching for a kill switch during an incident
// needs to know the blast radius, not a restatement of the flag's name.

import type { FeatureFlagName } from '@/types/admin-feature-flags';

export interface FlagCopy {
  title: string;
  /** What the flag governs while it is on. */
  description: string;
  /** What turning it OFF actually does. Shown on the card and in the confirm. */
  whenOff: string;
  /** Confirm-modal title, used only when switching a flag off. */
  confirmTitle: string;
}

export const FLAG_COPY: Record<FeatureFlagName, FlagCopy> = {
  aiScoringEnabled: {
    title: 'Applicant scoring',
    description: 'AI scoring of applicant resumes against the posting.',
    whenOff: 'New applications are still accepted and queued for scoring, but nothing is scored until this is switched back on. No queued job is lost — the queue simply stops draining.',
    confirmTitle: 'Pause applicant scoring?',
  },
  publicApplyEnabled: {
    title: 'Public applications',
    description: 'Candidates submitting applications through public job pages.',
    whenOff: 'Candidates can still read every careers page, but submitting an application returns a "temporarily disabled" message. This is candidate-visible — use it only during an incident.',
    confirmTitle: 'Stop accepting applications?',
  },
};

/** Order shown on the page: least to most candidate-visible. */
export const FLAG_ORDER: FeatureFlagName[] = [
  'aiScoringEnabled',
  'publicApplyEnabled',
];
