// FILE: src/services/public/application-status-service.js
// Signed-token candidate self-service application status check and withdrawal,
// with DPDP consent revocation and immutable audit logging.

import crypto from 'node:crypto';
import { ObjectId } from 'mongodb';
import { col } from '../../Db/connection.js';
import { APPLY_URL, JWT_SECRET } from '../../env.js';
import { HttpError } from '../../middleware/error-handler-middleware.js';
import { appendAuditLog as defaultAppendAuditLog } from '../../models/dpdp/audit-log-model.js';
import { createStageChange as defaultCreateStageChange } from '../../models/public/index.js';

export const APPLICATION_STATUS_TTL_MS = 30 * 24 * 60 * 60 * 1000;

function computeSignature(payload, secret) {
  return crypto.createHmac('sha256', secret).update(payload).digest('base64url');
}

/** Mint a signed token granting a candidate access to check/withdraw one application. */
export function signApplicationStatusToken(
  applicationId,
  ttlMs = APPLICATION_STATUS_TTL_MS,
  secret = JWT_SECRET || 'dev-status-secret',
) {
  const id = String(applicationId);
  const expiresAt = Date.now() + ttlMs;
  const payload = `${id}.${expiresAt}`;
  const signature = computeSignature(payload, secret);
  return Buffer.from(`${payload}.${signature}`).toString('base64url');
}

/** Build the candidate-facing self-service status URL. */
export function buildApplicationStatusUrl(token) {
  const base = (APPLY_URL || 'http://localhost:3001/apply').replace(/\/$/, '');
  return `${base}/status?token=${encodeURIComponent(token)}`;
}

/** Verify and decode a signed status token. Throws 401 on any mismatch/expiry. */
export function verifyApplicationStatusToken(
  token,
  secret = JWT_SECRET || 'dev-status-secret',
  nowMs = Date.now(),
) {
  try {
    const decoded = Buffer.from(String(token || ''), 'base64url').toString('utf8');
    const parts = decoded.split('.');
    if (parts.length !== 3) throw new Error('malformed');
    const [applicationId, expiresAtRaw, signature] = parts;
    const expiresAt = Number(expiresAtRaw);
    if (!applicationId || !Number.isFinite(expiresAt) || nowMs > expiresAt) {
      throw new Error('expired');
    }
    const expected = computeSignature(`${applicationId}.${expiresAtRaw}`, secret);
    const sigBuf = Buffer.from(signature);
    const expBuf = Buffer.from(expected);
    if (sigBuf.length !== expBuf.length || !crypto.timingSafeEqual(sigBuf, expBuf)) {
      throw new Error('bad signature');
    }
    return { applicationId };
  } catch (err) {
    if (err instanceof HttpError) throw err;
    throw new HttpError(401, 'Invalid or expired status link.', 'INVALID_STATUS_TOKEN');
  }
}

async function defaultLoadApplicationBundle(applicationId) {
  if (!ObjectId.isValid(applicationId)) return null;
  const appOid = new ObjectId(applicationId);
  const application = await (await col('applications')).findOne({ _id: appOid });
  if (!application) return null;

  const [company, job, stage] = await Promise.all([
    (await col('companies')).findOne({ _id: application.companyId }),
    (await col('jobs')).findOne({ _id: application.jobId }),
    application.stageId ? (await col('stages')).findOne({ _id: application.stageId }) : null,
  ]);
  return { application, company, job, stage };
}

async function defaultMarkWithdrawn(applicationId, { now, reason }) {
  const appOid = new ObjectId(String(applicationId));
  return (await col('applications')).findOneAndUpdate(
    { _id: appOid, 'archived.withdrawnByCandidate': { $ne: true } },
    {
      $set: {
        archived: {
          at: now,
          reasonId: null,
          note: reason || 'Withdrawn by candidate',
          withdrawnByCandidate: true,
        },
        'consent.withdrawnAt': now,
        'consent.futureOpportunitiesConsent': false,
        withdrawnAt: now,
        updatedAt: now,
      },
    },
    { returnDocument: 'after' },
  );
}

function projectCandidateStatus({ application, company, job, stage }) {
  const isWithdrawn = Boolean(application.archived?.withdrawnByCandidate || application.withdrawnAt);
  const status = isWithdrawn ? 'withdrawn' : (application.archived ? 'archived' : 'active');
  return {
    applicationId: String(application._id),
    companyName: company?.name ?? null,
    postingTitle: job?.title ?? null,
    stage: stage?.text ?? null,
    status,
    appliedAt: application.appliedAt ?? null,
    withdrawnAt: application.withdrawnAt ?? application.archived?.at ?? null,
    dpdpConsent: {
      dpdpAcceptedAt: application.consent?.dpdpAcceptedAt ?? null,
      futureOpportunitiesConsent: Boolean(application.consent?.futureOpportunitiesConsent),
      withdrawnAt: application.consent?.withdrawnAt ?? null,
    },
  };
}

/** Read candidate-safe application status using a signed status token. */
export async function getCandidateApplicationStatus(token, deps = {}) {
  const { loadBundle = defaultLoadApplicationBundle, secret } = deps;
  const { applicationId } = verifyApplicationStatusToken(token, secret);
  const bundle = await loadBundle(applicationId);
  if (!bundle?.application) {
    throw new HttpError(404, 'Application not found.', 'APPLICATION_NOT_FOUND');
  }
  return projectCandidateStatus(bundle);
}

/**
 * Withdraw an active application via signed token, revoke future-opportunities
 * DPDP consent, record stage history, and write an immutable audit log entry.
 */
export async function withdrawCandidateApplication(
  token,
  { reason = null, ipAddress = null, userAgent = null } = {},
  deps = {},
) {
  const {
    loadBundle = defaultLoadApplicationBundle,
    markWithdrawn = defaultMarkWithdrawn,
    recordStageChange = defaultCreateStageChange,
    writeAuditLog = defaultAppendAuditLog,
    secret,
    now = new Date(),
  } = deps;

  const { applicationId } = verifyApplicationStatusToken(token, secret, now.getTime());
  const bundle = await loadBundle(applicationId);
  if (!bundle?.application) {
    throw new HttpError(404, 'Application not found.', 'APPLICATION_NOT_FOUND');
  }

  const cleanReason = typeof reason === 'string' && reason.trim()
    ? reason.trim().slice(0, 300)
    : null;

  if (bundle.application.archived?.withdrawnByCandidate || bundle.application.withdrawnAt) {
    return {
      ...projectCandidateStatus(bundle),
      withdrawn: true,
      alreadyWithdrawn: true,
    };
  }

  const updated = await markWithdrawn(bundle.application._id, { now, reason: cleanReason });
  const finalApp = updated ?? {
    ...bundle.application,
    archived: { at: now, reasonId: null, note: cleanReason || 'Withdrawn by candidate', withdrawnByCandidate: true },
    withdrawnAt: now,
    consent: {
      ...(bundle.application.consent ?? {}),
      futureOpportunitiesConsent: false,
      withdrawnAt: now,
    },
  };

  await recordStageChange({
    applicationId: bundle.application._id,
    fromStageId: bundle.application.stageId ?? null,
    toStageId: bundle.application.stageId ?? null,
    movedByUserId: null,
    note: cleanReason ? `Withdrawn by candidate: ${cleanReason}` : 'Withdrawn by candidate',
  });

  await writeAuditLog({
    event: 'CANDIDATE_APPLICATION_WITHDRAWN',
    actorType: 'candidate',
    actorId: bundle.application.contactId ?? null,
    targetType: 'application',
    targetId: bundle.application._id,
    purpose: 'dpdp_consent_withdrawal',
    metadata: {
      jobId: bundle.application.jobId ? String(bundle.application.jobId) : null,
      reason: cleanReason,
    },
    ipAddress,
    userAgent,
  });

  return {
    ...projectCandidateStatus({ ...bundle, application: finalApp }),
    withdrawn: true,
    alreadyWithdrawn: false,
  };
}
