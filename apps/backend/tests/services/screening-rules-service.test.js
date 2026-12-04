// FILE: tests/services/screening-rules-service.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  validateScreeningRules,
  evaluateScreeningRules,
} from '../../src/services/employer/screening-rules-service.js';
import { publicJob } from '../../src/api/public/apply-projections.js';

test('validateScreeningRules normalizes valid rules and rejects invalid inputs', () => {
  assert.equal(validateScreeningRules(null), null);
  assert.equal(validateScreeningRules(undefined), null);

  const normalized = validateScreeningRules({
    minYearsExperience: 3,
    autoShortlistOnPass: true,
    autoTagOnPass: [' Fast-Track ', 'fast-track', 'Senior'],
    autoTagOnKnockout: ['Knockout-Flagged'],
  });
  assert.deepEqual(normalized, {
    minYearsExperience: 3,
    autoShortlistOnPass: true,
    autoTagOnPass: ['fast-track', 'senior'],
    autoTagOnKnockout: ['knockout-flagged'],
  });

  assert.throws(() => validateScreeningRules({ minYearsExperience: -1 }), /between 0 and 60/);
  assert.throws(() => validateScreeningRules({ autoShortlistOnPass: 'yes' }), /boolean/);
  assert.throws(() => validateScreeningRules('bad'), /object/);
});

test('evaluateScreeningRules shortlists and tags qualifying applicants, and flags knockouts', () => {
  const rules = validateScreeningRules({
    minYearsExperience: 2,
    autoShortlistOnPass: true,
    autoTagOnPass: ['auto-qualified'],
    autoTagOnKnockout: ['knockout-flagged'],
  });

  const pass = evaluateScreeningRules({
    rules,
    yearsExperience: 4,
    screeningAnswers: [{ questionId: 'q1', flagged: false }],
    defaultStageId: 'stage-applied',
    shortlistStageId: 'stage-shortlisted',
  });
  assert.equal(pass.initialStageId, 'stage-shortlisted');
  assert.deepEqual(pass.tags, ['auto-qualified']);
  assert.equal(pass.ruleOutcome, 'auto_shortlisted');

  const knockout = evaluateScreeningRules({
    rules,
    yearsExperience: 5,
    screeningAnswers: [{ questionId: 'q1', flagged: true }],
    defaultStageId: 'stage-applied',
    shortlistStageId: 'stage-shortlisted',
  });
  assert.equal(knockout.initialStageId, 'stage-applied');
  assert.deepEqual(knockout.tags, ['knockout-flagged']);
  assert.equal(knockout.ruleOutcome, 'knockout_flagged');

  const lowExp = evaluateScreeningRules({
    rules,
    yearsExperience: 1,
    screeningAnswers: [{ questionId: 'q1', flagged: false }],
    defaultStageId: 'stage-applied',
    shortlistStageId: 'stage-shortlisted',
  });
  assert.equal(lowExp.initialStageId, 'stage-applied');
  assert.deepEqual(lowExp.tags, []);
  assert.equal(lowExp.ruleOutcome, 'below_min_experience');
});

test('publicJob strips employer screeningRules from public job responses', () => {
  const job = publicJob({
    _id: '65a000000000000000000001',
    slug: 'backend-eng',
    title: 'Backend Engineer',
    description: 'Build APIs',
    descriptionPlain: 'Build APIs',
    location: 'Bengaluru',
    workplaceType: 'remote',
    employmentType: 'full-time',
    status: 'active',
    screeningQuestions: [],
    screeningRules: {
      minYearsExperience: 2,
      autoShortlistOnPass: true,
      autoTagOnPass: ['auto-qualified'],
      autoTagOnKnockout: [],
    },
  });
  assert.equal('screeningRules' in job, false);
});
