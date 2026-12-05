import type { NextConfig } from 'next';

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
};

export default nextConfig;
