'use client';
// FILE: src/components/landing/LandingNav.tsx
// The landing page's own header. Guests only (page.tsx redirects signed-in
// seekers to /jobs), so there is no user menu, no theme toggle, no quick stat:
// a monogram, two mono links, "Sign in" and one white pill. It replaces the
// shared TopNav on "/" — SeekerAppShell hands the chrome to the landing there.
import { useEffect } from 'react';
import { useMagnetic } from '../../hooks/shared/useMagnetic';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import BrandMark from '../BrandMark';
import { BRAND, COPY } from '../../theme/brand';

// In-page anchors on the homepage; legal pages link back to them.
const LINKS = [
  { href: '/#features', label: 'Features' },
  { href: '/#how', label: 'How it works' },
  { href: '/harbor', label: 'Harbor tasks' },
] as const;

export default function LandingNav() {
  const pathname = usePathname();
  // The one control the page is actually asking you to press leans toward the
  // cursor before you reach it.
  const pillRef = useMagnetic<HTMLSpanElement>(64, 0.3);

  // iOS Safari paints the overscroll and status-bar areas with <html>'s own
  // background, which the app sets to parchment. While a landing page is
  // mounted the document itself goes ink, and is restored on the way out so
  // the app pages keep their theme.
  useEffect(() => {
    const root = document.documentElement;
    const previous = { background: root.style.background, colorScheme: root.style.colorScheme };
    root.style.background = '#09090B';
    root.style.colorScheme = 'dark';
    return () => {
      root.style.background = previous.background;
      root.style.colorScheme = previous.colorScheme;
    };
  }, []);

  return (
    <header className="hm-nav">
      <div className="hm-nav__inner">
        <Link href="/" className="hm-nav__brand" aria-label={BRAND.appName}>
          <BrandMark size={22} />
          <span className="hm-nav__word hm-mono">{BRAND.appName}</span>
        </Link>

        <nav className="hm-nav__links" aria-label="Primary">
          {LINKS.map(link => (
            <Link
              key={link.href}
              href={link.href}
              className="hm-nav__link hm-mono"
              aria-current={pathname === link.href ? 'page' : undefined}
            >
              {link.label}
            </Link>
          ))}
        </nav>

        <div className="hm-nav__spacer" />

        <Link href="/employer/login" className="hm-nav__signin hm-mono">{COPY.home.navSignIn}</Link>
        {/* The lean is written to this wrapper's transform and the press
            scale to the pill's own, so the two never overwrite each other. */}
        <span className="hm-nav__cta" ref={pillRef}>
          <Link href="/employer/login" className="hm-pill hm-pill--solid hm-pill--sm hm-pill--magnetic">
            {COPY.hire.primaryCTA}
          </Link>
        </span>
      </div>
    </header>
  );
}
