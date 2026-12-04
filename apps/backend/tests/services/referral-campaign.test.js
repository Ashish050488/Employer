// FILE: tests/services/referral-campaign.test.js
import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  validateReferralCampaignOptions,
  isReferralLinkUsable,
  computeReferralMetrics,
} from '../../src/services/employer/referral-validators.js';
import { resolveReferralAttribution } from '../../src/services/public/referral-attribution-service.js';

test('validateReferralCampaignOptions validates expiresAt and maxUses', () => {
  const now = new Date('2026-08-10T00:00:00Z');
  const valid = validateReferralCampaignOptions(
    { expiresAt: '2026-08-20T00:00:00Z', maxUses: 10 },
    now,
  );
  assert.equal(valid.maxUses, 10);
  assert.ok(valid.expiresAt instanceof Date);

  assert.deepEqual(
    validateReferralCampaignOptions({ expiresAt: null, maxUses: null }, now),
    { expiresAt: null, maxUses: null },
  );

  assert.throws(
    () => validateReferralCampaignOptions({ expiresAt: '2026-08-01T00:00:00Z' }, now),
    /future/,
  );
  assert.throws(
    () => validateReferralCampaignOptions({ maxUses: 0 }, now),
    /between 1 and 10000/,
  );
});

test('computeReferralMetrics and isReferralLinkUsable enforce expiry and maxUses', () => {
  const now = new Date('2026-08-10T12:00:00Z');
  const active = {
    isActive: true,
    clickCount: 40,
    applicationCount: 5,
    maxUses: 10,
    expiresAt: new Date('2026-08-15T00:00:00Z'),
  };
  assert.equal(isReferralLinkUsable(active, now).usable, true);
  assert.deepEqual(computeReferralMetrics(active, now), {
    conversionRate: 0.125,
    remainingUses: 5,
    isExpired: false,
    isCapped: false,
  });

  const expired = { ...active, expiresAt: new Date('2026-08-10T00:00:00Z') };
  assert.deepEqual(isReferralLinkUsable(expired, now), { usable: false, reason: 'expired' });

  const capped = { ...active, applicationCount: 10 };
  assert.deepEqual(isReferralLinkUsable(capped, now), { usable: false, reason: 'cap_reached' });
  assert.equal(computeReferralMetrics(capped, now).remainingUses, 0);
});

test('resolveReferralAttribution ignores expired or capped referral tokens', async () => {
  const now = new Date('2026-08-10T12:00:00Z');
  const expiredLink = {
    _id: 'link-1',
    companyId: 'comp-1',
    isActive: true,
    referrerName: 'Priya',
    applicationCount: 1,
    maxUses: 5,
    expiresAt: new Date('2026-08-09T00:00:00Z'),
  };

  const res = await resolveReferralAttribution('tok123', 'comp-1', 'linkedin', {
    findByToken: async () => expiredLink,
    now,
  });
  assert.equal(res.source, 'apply_page');
  assert.equal(res.referralLinkId, null);
  assert.equal(res.sourceDetail, 'linkedin');
});
