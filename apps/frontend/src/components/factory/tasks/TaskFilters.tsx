'use client';
// FILE: src/components/factory/tasks/TaskFilters.tsx
// Search box and category filter for the catalog. Both live in the URL
// (?search=&category=) so a filtered view can be shared and survives reload;
// the server re-renders the first page. Search is debounced. "/" focuses it.

import { usePathname, useRouter, useSearchParams } from 'next/navigation';
import { useEffect, useRef, useState, useTransition } from 'react';
import { Search, X } from 'lucide-react';
import { Spinner } from '@/components/ui/Spinner';

const SEARCH_DEBOUNCE_MILLISECONDS = 250;

export default function TaskFilters({ categories }: { categories: string[] }) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const [isPending, startTransition] = useTransition();
  const activeCategory = searchParams.get('category') ?? '';
  const [searchText, setSearchText] = useState(searchParams.get('search') ?? '');
  const inputRef = useRef<HTMLInputElement>(null);

  const updateQuery = (changes: Record<string, string>) => {
    const next = new URLSearchParams(searchParams.toString());
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value); else next.delete(key);
    }
    const query = next.toString();
    startTransition(() => router.replace(query ? `${pathname}?${query}` : pathname, { scroll: false }));
  };

  useEffect(() => {
    if (searchText === (searchParams.get('search') ?? '')) return;
    const timeoutId = window.setTimeout(() => updateQuery({ search: searchText.trim() }), SEARCH_DEBOUNCE_MILLISECONDS);
    return () => window.clearTimeout(timeoutId);
    // updateQuery is recreated each render; the search text is the trigger.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchText]);

  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (event.key !== '/' || target?.closest('input, textarea, select, [contenteditable="true"]')) return;
      event.preventDefault();
      inputRef.current?.focus();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 10, marginBottom: 16 }}>
      <label style={{ position: 'relative', flex: '1 1 260px', maxWidth: 380 }}>
        <span className="sr-only">Search tasks</span>
        <Search size={14} aria-hidden className="fx-faint" style={{ position: 'absolute', left: 10, top: 9 }} />
        <input
          ref={inputRef}
          type="search"
          className="fx-input"
          placeholder="Search tasks"
          value={searchText}
          onChange={(event) => setSearchText(event.target.value)}
          onKeyDown={(event) => { if (event.key === 'Escape') setSearchText(''); }}
          style={{ width: '100%', paddingLeft: 30, paddingRight: 56 }}
        />
        <span style={{ position: 'absolute', right: 8, top: 7, display: 'flex', alignItems: 'center', gap: 6 }}>
          {isPending && <Spinner size={13} />}
          {searchText
            ? <button type="button" className="fx-button fx-button--ghost fx-button--small" style={{ height: 18, padding: '0 2px' }} aria-label="Clear search" onClick={() => setSearchText('')}><X size={12} aria-hidden /></button>
            : <kbd className="fx-kbd" aria-hidden>/</kbd>}
        </span>
      </label>
      <div className="fx-segmented" role="radiogroup" aria-label="Category">
        {['', ...categories].map((category) => (
          <button
            key={category || 'all'}
            type="button"
            role="radio"
            aria-checked={activeCategory === category}
            className="fx-segment"
            data-category={category || undefined}
            onClick={() => updateQuery({ category })}
          >
            {category || 'All'}
          </button>
        ))}
      </div>
    </div>
  );
}
