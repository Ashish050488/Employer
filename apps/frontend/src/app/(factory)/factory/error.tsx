'use client';
// FILE: src/app/(factory)/factory/error.tsx
// Any unexpected render failure inside the factory keeps the shell and offers a retry.
import { AlertTriangle } from 'lucide-react';
import FactoryEmptyState from '@/components/factory/shared/FactoryEmptyState';

export default function FactoryError({ error, reset }: { error: Error; reset: () => void }) {
  return (
    <div className="fx-card" style={{ marginTop: 24 }} role="alert">
      <FactoryEmptyState icon={<AlertTriangle size={18} />} title="Something went wrong" description={error.message || 'This screen failed to load.'} action={<button type="button" className="fx-button fx-button--small" onClick={reset}>Try again</button>} />
    </div>
  );
}
