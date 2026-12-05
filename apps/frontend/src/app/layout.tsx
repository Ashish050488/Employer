// FILE: src/app/layout.tsx
// Root layout. Loads fonts via next/font and exposes them as the CSS variables
// globals.css references, runs the pre-hydration theme script (no flash of the
// wrong palette), and mounts the global client providers.
import type { Metadata, Viewport } from 'next';
import { Inter, Source_Serif_4, JetBrains_Mono, Instrument_Serif, DM_Sans } from 'next/font/google';
import { Providers } from '../components/Providers';
import { SITE_URL } from '../lib/site-url';
import './globals.css';

const inter = Inter({ subsets: ['latin'], variable: '--font-inter', display: 'swap' });
const sourceSerif = Source_Serif_4({
  subsets: ['latin'], style: ['normal', 'italic'], variable: '--font-source-serif', display: 'swap',
});
const jetbrainsMono = JetBrains_Mono({ subsets: ['latin'], variable: '--font-jetbrains-mono', display: 'swap' });
// Instrument Serif (always italic) for display statements on /harbor; DM Sans for prose.
const instrumentSerif = Instrument_Serif({
  subsets: ['latin'], weight: '400', style: ['normal', 'italic'], variable: '--font-instrument-serif', display: 'swap',
});
const dmSans = DM_Sans({ subsets: ['latin'], variable: '--font-dm-sans', display: 'swap' });

// viewport-fit=cover makes env(safe-area-inset-*) real on notched phones.
export const viewport: Viewport = {
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
};

export const metadata: Metadata = {
  // Set only when a canonical origin is configured (NEXT_PUBLIC_SITE_URL).
  ...(SITE_URL ? { metadataBase: new URL(SITE_URL) } : {}),
  title: {
    default: 'Task Factory',
    template: '%s · Task Factory',
  },
  description: 'Generate, validate and inspect Harbor coding tasks for pallets/click.',
  openGraph: { type: 'website', siteName: 'Task Factory' },
  twitter: { card: 'summary_large_image' },
};

// Runs before first paint: resolves the theme from the 'jm-theme' key (dark by
// default) and stamps data-theme so the server HTML paints the right palette.
const THEME_SCRIPT = `(function(){try{var m=localStorage.getItem('jm-theme');if(m!=='dark'&&m!=='light'){m='dark';}document.documentElement.setAttribute('data-theme',m);}catch(e){document.documentElement.setAttribute('data-theme','dark');}})();`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const fontVars = `${inter.variable} ${sourceSerif.variable} ${jetbrainsMono.variable} ${instrumentSerif.variable} ${dmSans.variable}`;
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className={fontVars} suppressHydrationWarning={true}>
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
