// FILE: src/env.js
// Central env loader. Fails loudly when critical secrets are missing.

import 'dotenv/config';

function required(name) {
  const value = process.env[name];
  if (!value) {
    console.warn(`[env] Missing required env var: ${name}`);
  }
  return value || '';
}

export const MONGO_URI = required('MONGO_URI');
export const GOOGLE_CLIENT_ID = required('GOOGLE_CLIENT_ID');
export const JWT_SECRET = required('JWT_SECRET');

// Employer auth — fully separate identity stack from the seeker JWT_SECRET.
// A leaked/forged seeker token must never authenticate against employer routes.
export const EMPLOYER_JWT_SECRET = required('EMPLOYER_JWT_SECRET');
export const EMPLOYER_COOKIE_NAME = 'jm_employer_token';
export const EMPLOYER_JWT_EXPIRY = '7d'; // matches seeker for consistency

// Secret for signing resume-download URLs (HMAC-SHA256). Production MUST set this
// explicitly; the EMPLOYER_JWT_SECRET fallback is a dev convenience only (both are
// server-side secrets), and the last literal keeps tests/boot working with neither.
export const RESUME_URL_SECRET = process.env.RESUME_URL_SECRET
  || process.env.EMPLOYER_JWT_SECRET
  || 'dev-resume-secret';

// Secret for signing assignment file tokens — staging fileIds AND employer download
// URLs (HMAC-SHA256). Deliberately SEPARATE from RESUME_URL_SECRET: rotating one
// must not invalidate the other, and a leak of either must not grant the other's
// files. Production MUST set this explicitly; the EMPLOYER_JWT_SECRET fallback is a
// dev convenience only, and the last literal keeps tests/boot working with neither.
export const ASSIGNMENT_URL_SECRET = process.env.ASSIGNMENT_URL_SECRET
  || process.env.EMPLOYER_JWT_SECRET
  || 'dev-assignment-secret';

export const NODE_ENV = process.env.NODE_ENV || 'development';
export const IS_PRODUCTION = NODE_ENV === 'production';
export const PORT = parseInt(process.env.PORT, 10) || 3000;

export const FRONTEND_URL = process.env.FRONTEND_URL || 'http://localhost:5173';

// ─── Subdomain routing (NAMING-CONVENTIONS §17) ───────────────────
// Cookie scope. '.jobmesh.in' (leading dot) makes one session valid across every
// *.jobmesh.in host, so a seeker stays signed in walking from jobmesh.in to
// apply.jobmesh.in. MUST stay unset in local dev — a domain attribute on
// localhost is rejected by some browsers and would silently break login.
export const COOKIE_DOMAIN = process.env.COOKIE_DOMAIN || '';

// Public origin of the apply/careers audience (apply.jobmesh.in in production).
// The backend needs it to build shareable referral URLs — those are pasted into
// emails and DMs, so they must be absolute and must point at the APPLY host, not
// at whichever host happened to serve the employer's request. Falls back to the
// same-origin /apply path under FRONTEND_URL, which is how a single-host deploy
// serves careers pages.
export const APPLY_URL = process.env.APPLY_URL || `${FRONTEND_URL}/apply`;

// Extra browser origins allowed to call the API with credentials, comma-separated.
// Every *.jobmesh.in host is already allowed by pattern in server.js; this exists
// for one-off origins (a staging host, a preview deploy) without a code change.
export const CORS_ALLOWED_ORIGINS = (process.env.CORS_ALLOWED_ORIGINS || '')
  .split(',')
  .map((origin) => origin.trim())
  .filter(Boolean);

// Admin identity is MongoDB-backed (admin_users collection) + jm_admin_token
// cookie — no longer env-based. ADMIN_JWT_TTL_HOURS sets the admin session length
// (short, mature-SaaS style; defaults 8h). INITIAL_ADMIN_EMAILS is bootstrap-only:
// read once by src/scripts/seed-initial-admins.js, then deleted from prod .env.
export const ADMIN_JWT_TTL_HOURS = Number(process.env.ADMIN_JWT_TTL_HOURS) || 8;
export const INITIAL_ADMIN_EMAILS = (process.env.INITIAL_ADMIN_EMAILS || '')
  .split(',')
  .map(s => s.trim().toLowerCase())
  .filter(Boolean);

// ─── DPDP compliance (Step 4.5A) ──────────────────────────────────
// noticeVersion pins each consent to the notice text the user agreed to.
export const DPDP_NOTICE_VERSION = process.env.DPDP_NOTICE_VERSION
  || (IS_PRODUCTION ? required('DPDP_NOTICE_VERSION') : 'v1.0-2026-07');
export const DPDP_POLICY_URL = process.env.DPDP_POLICY_URL
  || (IS_PRODUCTION ? required('DPDP_POLICY_URL') : '/legal/privacy');
export const DPDP_GRIEVANCE_OFFICER_EMAIL = process.env.DPDP_GRIEVANCE_OFFICER_EMAIL
  || (IS_PRODUCTION ? required('DPDP_GRIEVANCE_OFFICER_EMAIL') : 'privacy@jobmesh.in');
// Reflects our use of Google AI Studio (cross-border processing).
export const DPDP_CROSS_BORDER_ENABLED = (process.env.DPDP_CROSS_BORDER_ENABLED ?? 'true') !== 'false';

// ─── Gemma JD extraction (Step 4.6) ───────────────────────────────
// Comma-separated API keys, ideally from DIFFERENT GCP projects (separate quota
// buckets, R2). All three have safe defaults so the server boots without them —
// extraction is simply disabled when no keys are configured.
export const GEMMA_API_KEYS = process.env.GEMMA_API_KEYS || '';
// Scraper JD extraction pool (batch). If empty, scraper falls back to GEMMA_API_KEYS.
export const GEMMA_SCRAPER_API_KEYS = process.env.GEMMA_SCRAPER_API_KEYS || '';
export const GEMMA_MODEL = process.env.GEMMA_MODEL || 'gemma-4-26b-a4b-it';
export const GEMMA_BASE_URL = process.env.GEMMA_BASE_URL || 'https://generativelanguage.googleapis.com/v1beta';

// ─── Groq (seeker tier) ────────────────────────────────────────────
// The seeker tier runs on Groq when keys are present, and falls back to the
// Gemini pool when they are not — so an empty GROQ_API_KEYS changes nothing.
// Why split the providers at all: seeker work is resume parsing and job
// matching, both of which happen while a person waits on a screen, and Groq
// returns a full structured parse in well under a second. Employer and scraper
// work is batch and stays on Gemini.
export const GROQ_API_KEYS = process.env.GROQ_API_KEYS || '';
export const GROQ_BASE_URL = process.env.GROQ_BASE_URL || 'https://api.groq.com/openai/v1';
// Verified against the account's own model list before being set as defaults.
// gpt-oss-120b leads on quality; qwen3.8-27b answered a full resume extraction
// correctly in 676ms; gpt-oss-20b is the last resort.
export const GROQ_SEEKER_MODELS = process.env.GROQ_SEEKER_MODELS
  || 'openai/gpt-oss-120b,qwen/qwen3.8-27b,openai/gpt-oss-20b';

// ─── AI per-operation switches ─────────────────────────────────────
// Each operation can be disabled independently without touching keys. Only the
// scraper defaults OFF — it is the bursty, lowest-value consumer of quota, so
// it must be opted into. Everything else defaults ON (backward compat).
export const SCRAPER_JD_EXTRACTION_ENABLED = process.env.SCRAPER_JD_EXTRACTION_ENABLED === 'false';
export const EMPLOYER_JD_EXTRACTION_ENABLED = process.env.EMPLOYER_JD_EXTRACTION_ENABLED !== 'false';
export const EMPLOYER_SCORING_ENABLED = process.env.EMPLOYER_SCORING_ENABLED !== 'false';

// ─── AI model cascades (comma-separated, first = preferred) ────────
// Reorder or add models from .env with no code change. Employer work gets the
// strongest models; seeker and scraper lead with the high-quota Gemma tiers.
export const EMPLOYER_AI_MODELS = process.env.EMPLOYER_AI_MODELS
  || 'gemini-3.6-flash,gemini-3.5-flash,gemini-3-flash,gemini-2.5-flash,gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemma-4-31b,gemma-4-26b-a4b-it';
export const SEEKER_AI_MODELS = process.env.SEEKER_AI_MODELS
  || 'gemma-4-26b-a4b-it,gemma-4-31b,gemini-3.1-flash-lite,gemini-3.5-flash-lite';
export const SCRAPER_AI_MODELS = process.env.SCRAPER_AI_MODELS
  || 'gemma-4-26b-a4b-it,gemma-4-31b,gemini-3.1-flash-lite,gemini-3.5-flash-lite';

// Stop at this fraction of a model's published limit, leaving headroom for
// clock skew and requests already in flight.
export const AI_SAFETY_MARGIN = Number(process.env.AI_SAFETY_MARGIN) || 0.85;

// ─── Transactional email (Resend) ─────────────────────────────────
// All optional at boot. An empty RESEND_API_KEY simply disables outbound email —
// sendTransactionalEmail() returns { sent: false } instead of throwing, so the
// server boots and every caller's flow survives without email configured.
export const RESEND_API_KEY = process.env.RESEND_API_KEY || '';

// Svix signing secret for Resend's delivery webhooks. Unset means the webhook
// receiver refuses every request (503) rather than trusting unsigned events —
// an unverified webhook is an open write endpoint.
export const RESEND_WEBHOOK_SECRET = process.env.RESEND_WEBHOOK_SECRET || '';

// Verified sender identity. Defaults are our real production identity, so a
// missing var can never produce a malformed or unverified From header.
export const EMAIL_FROM_ADDRESS = process.env.EMAIL_FROM_ADDRESS || 'hello@jobmesh.in';
export const EMAIL_FROM_NAME = process.env.EMAIL_FROM_NAME || 'JobMesh';
// Empty means "omit replyTo entirely" — replies then go to the From address,
// which is always a safe default.
export const EMAIL_REPLY_TO_ADDRESS = process.env.EMAIL_REPLY_TO_ADDRESS || '';
// Master switch: anything other than the literal
// 'false' keeps email on, so an unset var never silently disables sending.
export const EMAIL_ENABLED = process.env.EMAIL_ENABLED !== 'false';
// Gates the 24h interview-reminder sweep. Same contract: only the literal
// 'false' disables it, so an unset var keeps reminders working.
export const INTERVIEW_REMINDERS_ENABLED = process.env.INTERVIEW_REMINDERS_ENABLED !== 'false';


// GitHub's GraphQL API needs a token even for entirely public data: unauthenticated
// REST is capped at 60 requests/hour per IP, which one busy applicant list would
// exhaust. A fine-grained PAT with NO scopes is enough — the token buys rate limit,
// not access. Server-side only; it must never reach the frontend.
//
// Optional by design, and NOT via required(): a missing token disables the GitHub
// panels and leaves the rest of the app running, which is the right failure for a
// nice-to-have integration.
export const GITHUB_API_TOKEN = process.env.GITHUB_API_TOKEN || '';
export const GITHUB_ENABLED = GITHUB_API_TOKEN !== '';
