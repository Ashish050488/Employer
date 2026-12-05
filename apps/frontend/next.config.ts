import type { NextConfig } from 'next';

// Headers that cost nothing and close common browser-side gaps. The CSP sets
// only directives that cannot break Next's inline bootstrap scripts or the
// cross-origin API calls (no script-src / connect-src here).
const SECURITY_HEADERS = [
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'X-Frame-Options', value: 'DENY' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  { key: 'Permissions-Policy', value: 'camera=(), microphone=(), geolocation=(), payment=()' },
  { key: 'Content-Security-Policy', value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'" },
];

const nextConfig: NextConfig = {
  // Self-contained server bundle for `node .next/standalone/server.js`.
  output: 'standalone',
  // The floating Next badge sits on top of the UI during local review and gets
  // mistaken for part of the design.
  devIndicators: false,
  // Type safety is enforced by `tsc --noEmit` and lint by a separate `eslint .`
  // run. The build's own lint pass otherwise reports errors in Next's generated
  // `.next/types/validator.ts`, which is not source we control.
  eslint: { ignoreDuringBuilds: true },
  // No `X-Powered-By: Next.js` banner.
  poweredByHeader: false,
  // Never publish client source maps (this is Next's default; pinned on purpose).
  productionBrowserSourceMaps: false,
  async headers() {
    return [{ source: '/:path*', headers: SECURITY_HEADERS }];
  },
};

export default nextConfig;
