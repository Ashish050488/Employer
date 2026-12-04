// FILE: src/services/public/referral-attribution-service.js
// Resolves a `?ref=` token from a public apply submission into the attribution
// fields an application carries. Kept out of apply-service because both apply
// paths (plain and transactional) need it and neither should grow another branch.
//
// EVERY FAILURE IS SILENT. An unknown, deactivated, tampered or cross-company
// token yields "no referral" and the application proceeds as a normal apply-page
// submission. A candidate must never be blocked from applying because the link
// someone sent them had gone stale — the attribution is our bookkeeping, not a
// condition of their application.

import { findReferralLinkByToken as defaultFindReferralLinkByToken } from '../../models/employer/referral-link-model.js';
import { isReferralLinkUsable } from '../employer/referral-validators.js';

/** What an unattributed application carries. Also the shape returned on any miss. */
const NO_REFERRAL = Object.freeze({
  source: 'apply_page', sourceDetail: null, referralLinkId: null, referralLink: null,
});

export async function resolveReferralAttribution(
  token, companyId, utmSource = null, { findByToken = defaultFindReferralLinkByToken, now = new Date() } = {},
) {
  const fallback = { ...NO_REFERRAL, sourceDetail: utmSource ?? null };
  if (typeof token !== 'string' || token.trim() === '') return fallback;

  let link;
  try {
    link = await findByToken(token.trim());
  } catch (err) {
    // A referral lookup must never take an application down with it.
    console.warn('[referral] token lookup failed:', err.message);
    return fallback;
  }

  if (!isReferralLinkUsable(link, now).usable) return fallback;
  if (String(link.companyId) !== String(companyId)) {
    console.warn('[referral] token presented for a company that does not own it');
    return fallback;
  }

  return {
    source: 'referral',
    // The referrer's name, so the employer reads "Referral · Priya Shah" rather
    // than an opaque id. Falls back to the generic label when the name is missing.
    sourceDetail: link.referrerName ?? 'Referral',
    referralLinkId: link._id,
    referralLink: link,
  };
}
