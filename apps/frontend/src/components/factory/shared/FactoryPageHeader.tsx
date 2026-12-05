// FILE: src/components/factory/shared/FactoryPageHeader.tsx
// Eyebrow, title, optional subtitle and right-aligned actions for each screen.
import type { ReactNode } from 'react';

export default function FactoryPageHeader({
  eyebrow, title, subtitle, actions,
}: { eyebrow?: ReactNode; title: ReactNode; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="fx-page-header ui-rise">
      <div style={{ minWidth: 0 }}>
        {eyebrow && <div className="fx-eyebrow">{eyebrow}</div>}
        <h1 className="fx-page-title">{title}</h1>
        {subtitle && <p className="fx-page-subtitle">{subtitle}</p>}
      </div>
      {actions && <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>{actions}</div>}
    </header>
  );
}
