// FILE: src/app/(factory)/factory/runs/new/page.tsx
import Link from 'next/link';
import { ArrowLeft } from 'lucide-react';
import FactoryPageHeader from '@/components/factory/shared/FactoryPageHeader';
import NewRunForm from '@/components/factory/runs/NewRunForm';

export const metadata = { title: 'New run' };

export default function FactoryNewRunPage() {
  return (
    <>
      <Link href="/factory/runs" className="fx-button fx-button--ghost fx-button--small m-nudge m-nudge--back" style={{ marginBottom: 12, marginLeft: -8 }}>
        <ArrowLeft size={13} className="m-nudge__icon" aria-hidden /> Runs
      </Link>
      <FactoryPageHeader eyebrow="Pipeline" title="New run" subtitle="Queue a generation, validation or mutation run. You will land on its live console." />
      <NewRunForm />
    </>
  );
}
