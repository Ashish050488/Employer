'use client';
// FILE: src/components/factory/layout/FactoryShell.tsx
// The Task Factory app frame: a fixed sidebar (a slide-in drawer under 900px)
// with navigation, the "New run" action, live service status and the theme
// toggle. Pages render into <main>.

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import { Boxes, LayoutDashboard, ListChecks, Menu, Moon, Play, Sun, X } from 'lucide-react';
import { useTheme } from '@/context/theme/ThemeProvider';
import { useFactoryHealth } from './useFactoryHealth';

const NAVIGATION = [
  { href: '/factory', label: 'Overview', icon: LayoutDashboard, isExact: true },
  { href: '/factory/tasks', label: 'Tasks', icon: Boxes, isExact: false },
  { href: '/factory/runs', label: 'Runs', icon: ListChecks, isExact: false },
] as const;

function ServiceStatus() {
  const { connection, health, recheck } = useFactoryHealth();
  const tone = connection === 'online' ? 'success' : connection === 'offline' ? 'danger' : undefined;
  const label = connection === 'online' ? 'Service online' : connection === 'offline' ? 'Service offline' : 'Checking service…';
  return (
    <button type="button" className="fx-button fx-button--ghost fx-button--small" onClick={recheck} title="Re-check the Task Factory service" style={{ justifyContent: 'flex-start' }}>
      <span className="fx-badge" data-tone={tone} role="status" aria-live="polite">
        <span className="fx-dot" data-live={connection === 'online' || undefined} aria-hidden />
        {label}
      </span>
      {health?.version && <span className="fx-faint fx-mono">v{health.version}</span>}
    </button>
  );
}

function ThemeToggle() {
  const { isDark, toggle } = useTheme();
  return (
    <button type="button" className="fx-button fx-button--ghost fx-button--small" onClick={toggle} aria-label={isDark ? 'Switch to light theme' : 'Switch to dark theme'} style={{ justifyContent: 'flex-start' }}>
      {isDark ? <Sun size={14} aria-hidden /> : <Moon size={14} aria-hidden />}
      {isDark ? 'Light theme' : 'Dark theme'}
    </button>
  );
}

function isActive(pathname: string, href: string, isExact: boolean): boolean {
  return isExact ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);
}

export default function FactoryShell({ children }: { children: ReactNode }) {
  const pathname = usePathname() ?? '/factory';
  const [isMenuOpen, setIsMenuOpen] = useState(false);

  useEffect(() => { setIsMenuOpen(false); }, [pathname]);
  useEffect(() => {
    if (!isMenuOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => { if (event.key === 'Escape') setIsMenuOpen(false); };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isMenuOpen]);

  return (
    <div className="factory-root">
      <div className="fx-shell" data-menu-open={isMenuOpen || undefined}>
        <header className="fx-topbar">
          <Link href="/factory" className="fx-brand" style={{ padding: 0 }}>
            <span className="fx-brand-mark"><Boxes size={15} aria-hidden /></span> Task Factory
          </Link>
          <button type="button" className="fx-button fx-icon-button" aria-label="Open navigation" aria-expanded={isMenuOpen} onClick={() => setIsMenuOpen(true)}>
            <Menu size={16} aria-hidden />
          </button>
        </header>
        {isMenuOpen && <div className="fx-scrim" onClick={() => setIsMenuOpen(false)} aria-hidden />}
        <aside className="fx-sidebar" aria-label="Task Factory">
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
            <Link href="/factory" className="fx-brand">
              <span className="fx-brand-mark"><Boxes size={15} aria-hidden /></span> Task Factory
            </Link>
            {isMenuOpen && (
              <button type="button" className="fx-button fx-button--ghost fx-icon-button" aria-label="Close navigation" onClick={() => setIsMenuOpen(false)}>
                <X size={16} aria-hidden />
              </button>
            )}
          </div>
          <Link href="/factory/runs/new" className="fx-button fx-button--primary" style={{ marginBottom: 12 }}>
            <Play size={14} aria-hidden /> New run
          </Link>
          <nav aria-label="Primary" style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
            {NAVIGATION.map(({ href, label, icon: Icon, isExact }) => (
              <Link key={href} href={href} className="fx-nav-link" aria-current={isActive(pathname, href, isExact) ? 'page' : undefined}>
                <Icon size={16} aria-hidden /> {label}
              </Link>
            ))}
          </nav>
          <div className="fx-sidebar-footer">
            <ServiceStatus />
            <ThemeToggle />
            <Link href="/harbor" className="fx-nav-link" style={{ fontSize: 'var(--fx-text-sm)' }}>Pipeline showcase ↗</Link>
          </div>
        </aside>
        <main id="factory-main" className="fx-main">
          <div className="fx-container">{children}</div>
        </main>
      </div>
    </div>
  );
}
