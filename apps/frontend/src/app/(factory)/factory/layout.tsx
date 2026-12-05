// FILE: src/app/(factory)/factory/layout.tsx
// Task Factory product shell: every /factory screen renders inside the
// sidebar layout. Pages fetch their own data on the server.
import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import FactoryShell from '@/components/factory/layout/FactoryShell';

export const metadata: Metadata = {
  title: { default: 'Task Factory', template: '%s · Task Factory' },
  description: 'Generate, validate and inspect Harbor coding tasks.',
  robots: { index: false, follow: false },
};

export default function FactoryLayout({ children }: { children: ReactNode }) {
  return <FactoryShell>{children}</FactoryShell>;
}
