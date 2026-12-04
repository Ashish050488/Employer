// FILE: src/services/employer/screening-rules-service.js
// Validates and evaluates posting-level screening rules (auto-shortlist & auto-tagging)
// applied when a candidate submits an application.

import { HttpError } from '../../middleware/error-handler-middleware.js';

export const MAXIMUM_AUTO_TAGS = 5;
export const MAXIMUM_TAG_LENGTH = 32;

const invalid = (message) => new HttpError(400, message, 'INVALID_SCREENING_RULES');

function normalizeTagList(raw, fieldName) {
  if (raw === undefined || raw === null) return [];
  if (!Array.isArray(raw)) throw invalid(`${fieldName} must be an array of tag strings.`);
  const tags = [];
  const seen = new Set();
  for (const item of raw) {
    if (typeof item !== 'string') throw invalid(`Every tag in ${fieldName} must be a string.`);
    const normalized = item.trim().toLowerCase();
    if (!normalized) continue;
    if (normalized.length > MAXIMUM_TAG_LENGTH) {
      throw invalid(`Tags in ${fieldName} must be ${MAXIMUM_TAG_LENGTH} characters or fewer.`);
    }
    if (!seen.has(normalized)) {
      seen.add(normalized);
      tags.push(normalized);
    }
  }
  if (tags.length > MAXIMUM_AUTO_TAGS) {
    throw invalid(`${fieldName} may contain at most ${MAXIMUM_AUTO_TAGS} tags.`);
  }
  return tags;
}

/**
 * Validate and normalize posting screeningRules.
 * Returns null when omitted or null so postings without rules keep their legacy shape.
 */
export function validateScreeningRules(raw) {
  if (raw === undefined || raw === null) return null;
  if (typeof raw !== 'object' || Array.isArray(raw)) {
    throw invalid('screeningRules must be an object or null.');
  }

  let minYearsExperience = null;
  if (raw.minYearsExperience !== undefined && raw.minYearsExperience !== null && raw.minYearsExperience !== '') {
    const parsed = Number(raw.minYearsExperience);
    if (!Number.isFinite(parsed) || parsed < 0 || parsed > 60) {
      throw invalid('minYearsExperience must be a number between 0 and 60.');
    }
    minYearsExperience = Math.floor(parsed * 10) / 10;
  }

  if (raw.autoShortlistOnPass !== undefined && typeof raw.autoShortlistOnPass !== 'boolean') {
    throw invalid('autoShortlistOnPass must be a boolean.');
  }

  return {
    minYearsExperience,
    autoShortlistOnPass: raw.autoShortlistOnPass === true,
    autoTagOnPass: normalizeTagList(raw.autoTagOnPass, 'autoTagOnPass'),
    autoTagOnKnockout: normalizeTagList(raw.autoTagOnKnockout, 'autoTagOnKnockout'),
  };
}

/**
 * Evaluate screening rules for an incoming application.
 * Pure function — returns initialStageId, initial tags, and initial stage note.
 */
export function evaluateScreeningRules({
  rules,
  yearsExperience = null,
  screeningAnswers = [],
  defaultStageId,
  shortlistStageId = null,
}) {
  if (!rules) {
    return {
      initialStageId: defaultStageId,
      tags: [],
      ruleOutcome: 'default',
      initialStageNote: 'Application received',
    };
  }

  const hasKnockout = Array.isArray(screeningAnswers)
    && screeningAnswers.some((answer) => answer?.flagged === true);

  const meetsExperience = rules.minYearsExperience == null
    || (typeof yearsExperience === 'number'
      && Number.isFinite(yearsExperience)
      && yearsExperience >= rules.minYearsExperience);

  if (!hasKnockout && meetsExperience) {
    const canShortlist = rules.autoShortlistOnPass === true && Boolean(shortlistStageId);
    return {
      initialStageId: canShortlist ? shortlistStageId : defaultStageId,
      tags: [...(rules.autoTagOnPass ?? [])],
      ruleOutcome: canShortlist ? 'auto_shortlisted' : 'passed',
      initialStageNote: canShortlist ? 'Auto-shortlisted by screening rules' : 'Application received',
    };
  }

  return {
    initialStageId: defaultStageId,
    tags: hasKnockout ? [...(rules.autoTagOnKnockout ?? [])] : [],
    ruleOutcome: hasKnockout ? 'knockout_flagged' : 'below_min_experience',
    initialStageNote: 'Application received',
  };
}
