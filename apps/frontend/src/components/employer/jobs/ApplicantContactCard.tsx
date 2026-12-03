'use client';
// FILE: src/components/employer/jobs/ApplicantContactCard.tsx
// Candidate contact details as a "business card" at the top of the applicant sidebar, so
// the employer reaches out from here instead of squinting at the PDF. Every value has a
// one-click copy; email/phone also carry mailto/tel, and profile links open in a new tab.
// Rows render only when the value is present, and the card disappears when there's nothing.

import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { Mail, Phone, Linkedin, Github, Globe, MapPin, Copy, Check } from 'lucide-react';
import { Card, Stack } from '@/components/ui';
import DoNotContactBanner from './parts/DoNotContactBanner';
import LeetCodeLookup from './parts/LeetCodeLookup';
import GitHubLookup from './parts/GitHubLookup';
import type { DoNotContact } from '@/types/employer-applicants';
import type { LeetCodeProfile, GitHubProfile } from '@/types/candidate-profile';

export interface ApplicantContact {
  /** The "never reach out again" flag. Renders first, above everything. */
  doNotContact?: DoNotContact | null;
  email?: string | null;
  phone?: string | null;
  linkedinUrl?: string | null;
  githubUrl?: string | null;
  portfolioUrl?: string | null;
  location?: string | null;
}

const LABEL_STYLE = {
  fontSize: '0.68rem', fontWeight: 700, letterSpacing: '0.06em',
  textTransform: 'uppercase' as const, color: 'var(--ink-faint)',
};
const VALUE_STYLE = {
  flex: 1, minWidth: 0, fontSize: '0.85rem', color: 'var(--ink)',
  overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' as const,
};
const ICON_BTN_STYLE = {
  display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
  width: 28, height: 28, borderRadius: 8, flexShrink: 0, cursor: 'pointer',
  background: 'transparent', border: '1px solid var(--border)', color: 'var(--ink-muted)',
};
const LINK_STYLE = { color: 'var(--accent)', textDecoration: 'none' };

/** Trim to a non-empty string, or null. Tolerates non-string values (defensive: the
 *  untyped backend could hand us an object for e.g. location — never render/crash on it). */
function str(value: unknown): string | null {
  return typeof value === 'string' && value.trim() ? value.trim() : null;
}

/** Prefix a bare host (linkedin.com/in/…) so the anchor resolves off-site, not in-app. */
function withProtocol(url: string): string {
  return /^https?:\/\//i.test(url) ? url : `https://${url}`;
}

/** Digits and a leading + only — tel: URIs must not carry spaces/punctuation (RFC 3966). */
function telHref(phone: string): string {
  return `tel:${phone.replace(/[^\d+]/g, '')}`;
}

function CopyButton({ value, label }: { value: string; label: string }) {
  const [copied, setCopied] = useState(false);
  const timer = useRef<number | undefined>(undefined);
  useEffect(() => () => { if (timer.current) window.clearTimeout(timer.current); }, []);
  async function copy() {
    try {
      await navigator.clipboard?.writeText(value);
      setCopied(true);
      if (timer.current) window.clearTimeout(timer.current);
      timer.current = window.setTimeout(() => setCopied(false), 1500);
    } catch {
      /* clipboard unavailable (denied / insecure context) — leave the icon unchanged */
    }
  }
  return (
    <button type="button" onClick={copy} aria-label={`${copied ? 'Copied' : 'Copy'} ${label}`} style={ICON_BTN_STYLE}>
      {copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
    </button>
  );
}

function Row({ icon, children, copyValue, copyLabel }: {
  icon: ReactNode; children: ReactNode; copyValue: string; copyLabel: string;
}) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
      <span style={{ display: 'inline-flex', color: 'var(--ink-faint)', flexShrink: 0 }}>{icon}</span>
      <span style={VALUE_STYLE}>{children}</span>
      <CopyButton value={copyValue} label={copyLabel} />
    </div>
  );
}

/**
 * "github.com/torvalds/repo" → "torvalds". Returns '' for anything that is not a
 * github.com profile URL, so a portfolio link pasted into the wrong field never
 * becomes a bogus lookup.
 */
function githubLoginFrom(url: string | null): string {
  const match = /(?:^|\/\/)(?:www\.)?github\.com\/([A-Za-z0-9](?:-?[A-Za-z0-9]){0,38})/.exec(url ?? '');
  return match ? match[1] : '';
}

function ExternalLink({ href, children }: { href: string; children: ReactNode }) {
  return <a href={href} target="_blank" rel="noopener noreferrer" style={LINK_STYLE}>{children}</a>;
}

export default function ApplicantContactCard({
  contact, applicationId, leetcode, leetcodeUsername, github, githubUsername,
}: {
  contact: ApplicantContact;
  /** Needed by the lookups, which write to this application. */
  applicationId: string;
  /** The resolved records: apply-form snapshot, employer lookup, or seeker profile. */
  leetcode?: LeetCodeProfile | null;
  github?: GitHubProfile | null;
  /** Seed the lookup boxes with whatever was last tried. */
  leetcodeUsername?: string | null;
  githubUsername?: string | null;
}) {
  const email = str(contact.email);
  const phone = str(contact.phone);
  const linkedin = str(contact.linkedinUrl);
  const githubUrl = str(contact.githubUrl);
  const portfolio = str(contact.portfolioUrl);
  const location = str(contact.location);

  const doNotContact = contact.doNotContact ?? null;

  // A flagged candidate with no contact details still gets the card: the warning is
  // the most important thing on it, and dropping the card would drop the warning.
  if (!email && !phone && !linkedin && !githubUrl && !portfolio && !location && !doNotContact?.flag) return null;

  return (
    // data-ph-mask: applicant contact PII masked in session replay (defence-in-depth).
    <div data-ph-mask style={{ display: 'contents' }}>
    <Card>
      <Stack gap={10}>
        {doNotContact?.flag && <DoNotContactBanner doNotContact={doNotContact} />}
        <div style={LABEL_STYLE}>Contact</div>
        {email && (
          <Row icon={<Mail size={15} aria-hidden="true" />} copyValue={email} copyLabel="email">
            <a href={`mailto:${email}`} style={LINK_STYLE}>{email}</a>
          </Row>
        )}
        {phone && (
          <Row icon={<Phone size={15} aria-hidden="true" />} copyValue={phone} copyLabel="phone">
            <a href={telHref(phone)} style={LINK_STYLE}>{phone}</a>
          </Row>
        )}
        {linkedin && (
          <Row icon={<Linkedin size={15} aria-hidden="true" />} copyValue={withProtocol(linkedin)} copyLabel="LinkedIn URL">
            <ExternalLink href={withProtocol(linkedin)}>LinkedIn profile</ExternalLink>
          </Row>
        )}
        {githubUrl && (
          <Row icon={<Github size={15} aria-hidden="true" />} copyValue={withProtocol(githubUrl)} copyLabel="GitHub URL">
            <ExternalLink href={withProtocol(githubUrl)}>GitHub profile</ExternalLink>
          </Row>
        )}
        {portfolio && (
          <Row icon={<Globe size={15} aria-hidden="true" />} copyValue={withProtocol(portfolio)} copyLabel="portfolio URL">
            <ExternalLink href={withProtocol(portfolio)}>Portfolio</ExternalLink>
          </Row>
        )}
        {location && (
          <Row icon={<MapPin size={15} aria-hidden="true" />} copyValue={location} copyLabel="location">
            {location}
          </Row>
        )}
        {/* Last in the card: the rows above are how you REACH this person, and
            this is how you read them. Always rendered — it either opens a record
            or offers to find one. */}
        <LeetCodeLookup
          applicationId={applicationId}
          initialData={leetcode}
          initialUsername={leetcodeUsername}
        />
        {/* Seeded from the profile URL the candidate typed on the form when no
            handle was captured — the recruiter usually has to type nothing. */}
        <GitHubLookup
          applicationId={applicationId}
          initialData={github}
          initialUsername={githubUsername ?? githubLoginFrom(githubUrl)}
        />
      </Stack>
    </Card>
    </div>
  );
}
