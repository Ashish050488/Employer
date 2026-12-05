// FILE: src/app/(factory)/factory/runs/page.tsx
import Link from 'next/link';
import { Play } from 'lucide-react';
import FactoryPageHeader from '@/components/factory/shared/FactoryPageHeader';
import RunsBrowser from '@/components/factory/runs/RunsBrowser';

export const metadata = { title: 'Runs' };

export default function FactoryRunsPage() {
  return (
    <>
      <FactoryPageHeader
        eyebrow="Pipeline"
        title="Runs"
        subtitle="Generation, validation and mutation runs. Active runs update live."
        actions={<Link href="/factory/runs/new" className="fx-button fx-button--primary"><Play size={14} aria-hidden /> New run</Link>}
      />
      <RunsBrowser />
    </>
  );
}
