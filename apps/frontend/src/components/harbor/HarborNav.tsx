'use client';
// FILE: src/components/harbor/HarborNav.tsx
// Header for the /harbor evidence page: the Task Factory mark, links into the
// factory, and one pill that opens it. The page is dark-only, so while it is
// mounted the document background goes ink (iOS paints overscroll with it).
import { useEffect } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { Boxes } from 'lucide-react';

const LINKS = [
  { href: '/factory', label: 'Overview' },
  { href: '/factory/tasks', label: 'Tasks' },
  { href: '/factory/runs', label: 'Runs' },
  { href: '/harbor', label: 'Evidence' },
] as const;

const HARBOR_BACKGROUND = '#09090B';

export default function HarborNav() {
  const pathname = usePathname();

  useEffect(() => {
    const root = document.documentElement;
    const previous = { background: root.style.background, colorScheme: root.style.colorScheme };
    root.style.background = HARBOR_BACKGROUND;
    root.style.colorScheme = 'dark';
    return () => {
      root.style.background = previous.background;
      root.style.colorScheme = previous.colorScheme;
    };
  }, []);

  return (
    <header className="hm-nav">
      <div className="hm-nav__inner">
        <Link href="/factory" className="hm-nav__brand" aria-label="Task Factory">
          <Boxes size={20} aria-hidden />
          <span className="hm-nav__word hm-mono">Task Factory</span>
        </Link>

        <nav className="hm-nav__links" aria-label="Primary">
          {LINKS.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className="hm-nav__link hm-mono"
              aria-current={pathname === link.href ? 'page' : undefined}
            >
              {link.label}
            </Link>
          ))}
        </nav>

        <div className="hm-nav__spacer" />

        <Link href="/factory/runs/new" className="hm-pill hm-pill--solid hm-pill--sm">
          New run
        </Link>
      </div>
    </header>
  );
}
