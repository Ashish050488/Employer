// FILE: src/services/employer/referral-validators.js
// Pure validators, usability checks, and conversion metrics for referral campaigns.

import { HttpError } from '../../middleware/error-handler-middleware.js';

const invalid = (message) => new HttpError(400, message, 'INVALID_REFERRAL_LIMITS');

/**
 * Validate optional campaign limits (`expiresAt` ISO timestamp/Date or null,
 * `maxUses` positive integer or null). Only keys actually present in `raw` are
 * included in the returned patch.
 */
export function validateReferralCampaignOptions(raw = {}, now = new Date()) {
  if (raw == null || typeof raw !== 'object' || Array.isArray(raw)) {
    throw invalid('Referral options must be an object.');
  }

  const out = {};
  if ('expiresAt' in raw) {
    if (raw.expiresAt === null || raw.expiresAt === '') {
      out.expiresAt = null;
    } else {
      const date = new Date(raw.expiresAt);
      if (Number.isNaN(date.getTime())) {
        throw invalid('expiresAt must be a valid ISO date.');
      }
      if (date.getTime() <= now.getTime()) {
        throw invalid('expiresAt must be in the future.');
      }
      out.expiresAt = date;
    }
  }

  if ('maxUses' in raw) {
    if (raw.maxUses === null || raw.maxUses === '') {
      out.maxUses = null;
    } else {
      const parsed = Number(raw.maxUses);
      if (!Number.isInteger(parsed) || parsed < 1 || parsed > 10000) {
        throw invalid('maxUses must be a whole number between 1 and 10000.');
      }
      out.maxUses = parsed;
    }
  }

  return out;
}

/** Determine whether a referral link can still attribute or show referrer info. */
export function isReferralLinkUsable(link, now = new Date()) {
  if (!link || link.isActive === false) {
    return { usable: false, reason: 'inactive' };
  }
  if (link.expiresAt && new Date(link.expiresAt).getTime() <= now.getTime()) {
    return { usable: false, reason: 'expired' };
  }
  if (link.maxUses != null && (link.applicationCount ?? 0) >= link.maxUses) {
    return { usable: false, reason: 'cap_reached' };
  }
  return { usable: true, reason: null };
}

/** Compute conversion rate and remaining capacity metrics for one referral link. */
export function computeReferralMetrics(link, now = new Date()) {
  const clicks = link.clickCount ?? 0;
  const applications = link.applicationCount ?? 0;
  const conversionRate = clicks > 0
    ? Math.round((applications / clicks) * 1000) / 1000
    : 0;
  const remainingUses = link.maxUses != null
    ? Math.max(0, link.maxUses - applications)
    : null;
  const isExpired = Boolean(link.expiresAt && new Date(link.expiresAt).getTime() <= now.getTime());
  const isCapped = link.maxUses != null && applications >= link.maxUses;

  return {
    conversionRate,
    remainingUses,
    isExpired,
    isCapped,
  };
}
