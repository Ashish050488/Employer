// FILE: src/components/factory/shared/FactoryEmptyState.tsx
// Centered empty / error placeholder with an icon, a line of explanation and
// an optional action.
import type { ReactNode } from 'react';

export default function FactoryEmptyState({
  icon, title, description, action,
}: { icon: ReactNode; title: string; description?: ReactNode; action?: ReactNode }) {
  return (
    <div className="fx-empty ui-fade">
      <span className="fx-empty-icon" aria-hidden>{icon}</span>
      <p style={{ margin: 0, fontWeight: 600, color: 'var(--fx-text)' }}>{title}</p>
      {description && <p style={{ margin: 0, maxWidth: 420, fontSize: 'var(--fx-text-sm)' }}>{description}</p>}
      {action && <div style={{ marginTop: 8 }}>{action}</div>}
    </div>
  );
}
