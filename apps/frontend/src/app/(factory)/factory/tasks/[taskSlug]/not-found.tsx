// FILE: src/app/(factory)/factory/tasks/[taskSlug]/not-found.tsx
import Link from 'next/link';
import { SearchX } from 'lucide-react';
import FactoryEmptyState from '@/components/factory/shared/FactoryEmptyState';

export default function TaskNotFound() {
  return (
    <div className="fx-card" style={{ marginTop: 24 }}>
      <FactoryEmptyState icon={<SearchX size={18} />} title="Task not found" description="It may have been removed, or the link is mistyped." action={<Link href="/factory/tasks" className="fx-button fx-button--small">Back to tasks</Link>} />
    </div>
  );
}
