// FILE: tests/services/application-status-service.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  signApplicationStatusToken,
  verifyApplicationStatusToken,
  getCandidateApplicationStatus,
  withdrawCandidateApplication,
} from '../../src/services/public/application-status-service.js';

const SECRET = 'test-status-secret';

test('status token signs, verifies, and rejects tampering or expiry', () => {
  const token = signApplicationStatusToken('65a000000000000000000010', 60_000, SECRET);
  const decoded = verifyApplicationStatusToken(token, SECRET);
  assert.equal(decoded.applicationId, '65a000000000000000000010');

  assert.throws(
    () => verifyApplicationStatusToken(`${token}x`, SECRET),
    /Invalid or expired/,
  );
  assert.throws(
    () => verifyApplicationStatusToken(token, 'wrong-secret'),
    /Invalid or expired/,
  );
  const expired = signApplicationStatusToken('65a000000000000000000010', -1000, SECRET);
  assert.throws(
    () => verifyApplicationStatusToken(expired, SECRET),
    /Invalid or expired/,
  );
});

test('getCandidateApplicationStatus returns candidate-safe status without leaking internal fields', async () => {
  const token = signApplicationStatusToken('65a000000000000000000010', 60_000, SECRET);
  const view = await getCandidateApplicationStatus(token, {
    secret: SECRET,
    loadBundle: async () => ({
      application: {
        _id: '65a000000000000000000010',
        stageId: 'stage-1',
        appliedAt: '2026-12-01T10:00:00Z',
        archived: null,
        consent: { dpdpAcceptedAt: '2026-12-01T10:00:00Z', futureOpportunitiesConsent: true },
        notes: ['secret internal note'],
        score: 92,
      },
      company: { name: 'Acme Labs' },
      job: { title: 'Backend Engineer' },
      stage: { text: 'Shortlisted' },
    }),
  });

  assert.equal(view.status, 'active');
  assert.equal(view.companyName, 'Acme Labs');
  assert.equal(view.postingTitle, 'Backend Engineer');
  assert.equal(view.stage, 'Shortlisted');
  assert.equal(view.dpdpConsent.futureOpportunitiesConsent, true);
  assert.equal('notes' in view, false);
  assert.equal('score' in view, false);
});

test('withdrawCandidateApplication revokes DPDP consent and writes stage + audit log', async () => {
  const token = signApplicationStatusToken('65a000000000000000000010', 60_000, SECRET);
  const stageChanges = [];
  const auditLogs = [];
  const now = new Date();

  const res = await withdrawCandidateApplication(
    token,
    { reason: 'Accepted another offer', ipAddress: '127.0.0.1', userAgent: 'node-test' },
    {
      secret: SECRET,
      now,
      loadBundle: async () => ({
        application: {
          _id: '65a000000000000000000010',
          companyId: 'comp-1',
          jobId: 'job-1',
          contactId: 'contact-1',
          stageId: 'stage-1',
          archived: null,
          appliedAt: '2026-12-01T10:00:00Z',
          consent: { dpdpAcceptedAt: '2026-12-01T10:00:00Z', futureOpportunitiesConsent: true },
        },
        company: { name: 'Acme Labs' },
        job: { title: 'Backend Engineer' },
        stage: { text: 'Shortlisted' },
      }),
      markWithdrawn: async (_id, { reason }) => ({
        _id: '65a000000000000000000010',
        stageId: 'stage-1',
        archived: { at: now, reasonId: null, note: reason, withdrawnByCandidate: true },
        withdrawnAt: now,
        appliedAt: '2026-12-01T10:00:00Z',
        consent: {
          dpdpAcceptedAt: '2026-12-01T10:00:00Z',
          futureOpportunitiesConsent: false,
          withdrawnAt: now,
        },
      }),
      recordStageChange: async (entry) => { stageChanges.push(entry); },
      writeAuditLog: async (entry) => { auditLogs.push(entry); },
    },
  );

  assert.equal(res.withdrawn, true);
  assert.equal(res.alreadyWithdrawn, false);
  assert.equal(res.status, 'withdrawn');
  assert.equal(res.dpdpConsent.futureOpportunitiesConsent, false);
  assert.ok(res.dpdpConsent.withdrawnAt);
  assert.equal(stageChanges.length, 1);
  assert.match(stageChanges[0].note, /Accepted another offer/);
  assert.equal(auditLogs.length, 1);
  assert.equal(auditLogs[0].event, 'CANDIDATE_APPLICATION_WITHDRAWN');
  assert.equal(auditLogs[0].purpose, 'dpdp_consent_withdrawal');
});
