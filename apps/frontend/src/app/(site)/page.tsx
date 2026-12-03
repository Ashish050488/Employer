// FILE: src/app/(site)/page.tsx
// The product homepage: the employer pitch, then the door to /employer/login.
import type { Metadata } from 'next';
import { absoluteUrl } from '@/lib/site-url';
import { BRAND, COPY } from '@/theme/brand';
import HireClient from '@/components/landing/HireClient';
import { LANDING_VIEWPORT } from '@/components/landing/landing-viewport';

// Ink status bar on iOS — see landing-viewport.ts.
export const viewport = LANDING_VIEWPORT;

export const metadata: Metadata = {
  title: COPY.hire.metaTitle,
  description: COPY.hire.metaDescription,
  alternates: { canonical: absoluteUrl('/') },
  openGraph: {
    title: COPY.hire.metaTitle,
    description: COPY.hire.metaDescription,
    url: absoluteUrl('/'),
    siteName: BRAND.appName,
    type: 'website',
    locale: 'en_IN',
  },
};

export default function HomePage() {
  return <HireClient />;
}
