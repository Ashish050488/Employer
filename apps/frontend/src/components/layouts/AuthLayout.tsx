// FILE: src/components/layouts/AuthLayout.tsx
// The one sign-in frame, for every audience (seeker, employer, admin): the
// a drawn mesh ground with a serif statement bleeding under the whole page,
// and a card floating to its right. On narrow windows the ground dims behind
// one centred card. Server-renderable:
// the split is a CSS grid with a media query (auth.css), not a viewport hook.
import type { ReactNode } from 'react';
import Link from 'next/link';
import BrandLogo from '../BrandLogo';
import { BRAND } from '@/theme/brand';

const MONO = 'var(--font-jetbrains-mono), ui-monospace, monospace';

export default function AuthLayout({
  children,
  eyebrow = 'For companies that hire',
  statement = 'Post once. Rank every applicant. Hire from one list.',
  homeHref = '/',
  cardAction,
}: {
  children?: ReactNode;
  /** Mono label above the statement on the photograph pane. */
  eyebrow?: string;
  /** The serif statement on the photograph pane. */
  statement?: string;
  /** Where the brand mark links. */
  homeHref?: string;
  /** Optional control in the card's top-right corner (a close link, say). */
  cardAction?: ReactNode;
}) {
  return (
    <div className="auth-root">
      <div className="auth-pane">
        {/* The ground is DRAWN, not photographed. This used to be an <img>
            pointing at /landing/ink-*.jpg; those files were removed with the
            rest of the landing photography, so every sign-in page — seeker,
            employer and admin — was requesting a missing file and rendering
            an empty pane behind the card.
            Two CSS layers replace it: a hairline mesh (the product is called
            JobMesh) and one slow accent bloom. Nothing downloads. */}
        <div className="auth-mesh" aria-hidden />
        <div className="auth-bloom" aria-hidden />
        <div className="auth-scrim" />
        <div className="auth-pane__copy">
          <Link href={homeHref} aria-label={BRAND.appName} className="press" style={{ textDecoration: 'none', display: 'inline-flex', width: 'fit-content' }}>
            <BrandLogo size="md" />
          </Link>
          <div>
            <p style={{ fontFamily: MONO, fontSize: 11, letterSpacing: '0.08em', textTransform: 'uppercase', opacity: 0.7, marginBottom: 14 }}>{eyebrow}</p>
            <h2 className="font-display" style={{ fontSize: 'clamp(2.2rem, 4vw, 3.4rem)', fontWeight: 400, letterSpacing: '-0.04em', lineHeight: 1.02, maxWidth: 520, textWrap: 'balance' }}>
              {statement}
            </h2>
          </div>
        </div>
      </div>

      <div className="auth-card-wrap">
        <div className="glass glass--strong auth-card">
          {cardAction && <div className="auth-card__action">{cardAction}</div>}
          <div className="auth-card__brand"><BrandLogo size="md" /></div>
          {children}
        </div>
      </div>
    </div>
  );
}
