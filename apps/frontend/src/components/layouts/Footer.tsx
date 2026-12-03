'use client';
// FILE: src/components/layouts/Footer.tsx
// The app footer for every audience: wordmark + one-line pitch, a Navigate
// column, a Legal column, then the disclaimer, cookie preferences and
// copyright. `audience` swaps the pitch, the navigation links and the
// disclaimer; the frame is identical so every product reads as one company.
// Legal pages live on the main site origin, so every audience links across.
import Link from 'next/link';
import { BRAND, COPY } from '../../theme/brand';
import BrandLogo from '../BrandLogo';
import { useAnalyticsConsent } from '../../hooks/useAnalyticsConsent';
import { getSiteUrl } from '../../lib/subdomain-urls';

/** 'candidate' is the apply / interview pages a company's applicants see. */
type Audience = 'candidate' | 'employer' | 'admin';
type FooterLink = [href: string, label: string, external?: boolean];

const MONO = 'var(--font-jetbrains-mono), ui-monospace, monospace';

const EMPLOYER = {
  description: 'Post once. Rank every applicant. Hire from one list.',
  disclaimer: 'Applicant data follows your retention schedule — candidates can request or erase it any time.',
  navigate: [
    ['/employer', 'Dashboard'],
    ['/employer/jobs', 'Postings'],
    ['/employer/assignments', 'Assignments'],
  ] as FooterLink[],
} as const;

const ADMIN = {
  description: 'Operations for JobMesh: employer access, flags and compliance.',
  disclaimer: 'Internal tooling. Every action here is written to the audit log.',
  navigate: [
    ['/admin/employer-access', 'Employer access'],
    ['/admin/flags', 'Flags'],
    ['/admin/audit-log', 'Audit log'],
  ] as FooterLink[],
} as const;

export default function Footer({ audience = 'candidate' }: { audience?: Audience }) {
  const year = new Date().getFullYear();
  const { openPreferences } = useAnalyticsConsent();
  const employer = audience === 'employer';
  const admin = audience === 'admin';
  // Every audience lives on its own subdomain in production.
  const crossOrigin = true;
  const copy = employer ? EMPLOYER : admin ? ADMIN : null;

  const navigate: FooterLink[] = copy ? copy.navigate : [];
  // Cross-origin from hire.jobmesh.in in production; same-origin in dev.
  const legal: FooterLink[] = [
    [crossOrigin ? getSiteUrl('/legal') : '/legal', COPY.footer.legalInfoLink, crossOrigin],
    [crossOrigin ? getSiteUrl('/legal/privacy') : '/legal/privacy', COPY.footer.privacyLink, crossOrigin],
    [crossOrigin ? getSiteUrl('/legal') : '/legal', COPY.footer.contactLink, crossOrigin],
  ];

  return (
    <footer style={{ borderTop: '1px solid var(--border)', marginTop: 'auto', position: 'relative' }}>
      <div style={{ maxWidth: 1200, margin: '0 auto', padding: '40px 24px 32px' }}>
        <div className="app-footer__grid">
          <div>
            <BrandLogo size="sm" />
            <p style={{ fontSize: '0.875rem', color: 'var(--ink-muted)', lineHeight: 1.65, marginTop: 14, maxWidth: 380 }}>
              {copy ? copy.description : BRAND.description}
            </p>
          </div>
          {navigate.length > 0 && <FooterColumn title={COPY.footer.navigateTitle} links={navigate} />}
          <FooterColumn title={COPY.footer.legalTitle} links={legal} />
        </div>

        <div style={{
          marginTop: 32, paddingTop: 20, borderTop: '1px solid var(--border)',
          display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12,
        }}>
          <p style={{ fontSize: '0.75rem', color: 'var(--ink-faint)', lineHeight: 1.6, maxWidth: 600 }}>
            {copy ? copy.disclaimer : COPY.footer.disclaimer}
          </p>
          <div style={{ display: 'flex', gap: 16, alignItems: 'center', flexWrap: 'wrap' }}>
            <button
              type="button"
              onClick={openPreferences}
              style={{
                fontSize: '0.75rem', color: 'var(--ink-muted)', background: 'none', border: 'none',
                padding: 0, cursor: 'pointer', textDecoration: 'underline',
              }}
            >
              Cookie preferences
            </button>
            <p style={{ fontSize: '0.75rem', color: 'var(--ink-faint)' }}>© {year} {BRAND.fullName}</p>
          </div>
        </div>
      </div>
    </footer>
  );
}

function FooterColumn({ title, links }: { title: string; links: FooterLink[] }) {
  const linkStyle = { fontSize: '0.875rem', color: 'var(--ink-muted)', textDecoration: 'none', lineHeight: 1.5 } as const;
  return (
    <div>
      <p style={{ fontFamily: MONO, fontSize: 11, fontWeight: 500, color: 'var(--ink)', marginBottom: 12, letterSpacing: '0.08em', textTransform: 'uppercase' }}>
        {title}
      </p>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {links.map(([to, label, external]) => external
          ? <a key={`${to}-${label}`} href={to} className="eb-crumb" style={linkStyle}>{label}</a>
          : <Link key={`${to}-${label}`} href={to} className="eb-crumb" style={linkStyle}>{label}</Link>)}
      </div>
    </div>
  );
}
