// FILE: src/components/factory/shared/SnapshotBanner.tsx
// Shown when a page rendered from the on-disk snapshot because the Task
// Factory service did not answer. Honest about what the reader is looking at.
import { CloudOff } from 'lucide-react';
import type { FactoryDataSource } from '@/types/factory';

export default function SnapshotBanner({ source }: { source: FactoryDataSource }) {
  if (source === 'live') return null;
  return (
    <div className="fx-banner" data-tone="warning" role="status" style={{ marginBottom: 20 }}>
      <CloudOff size={16} aria-hidden style={{ flexShrink: 0, marginTop: 2 }} />
      <span>
        <strong>Factory service offline.</strong> Showing a read-only snapshot built from the task files on disk.
        Runs and downloads are unavailable until the service is back.
      </span>
    </div>
  );
}
