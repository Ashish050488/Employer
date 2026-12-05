'use client';
// FILE: src/components/factory/runs/useFactoryToken.ts
// The bearer token for write calls (start / cancel runs). Seeded from
// NEXT_PUBLIC_FACTORY_API_TOKEN when set, otherwise typed by the operator and
// kept for this browser tab only (sessionStorage), never in the URL.
import { useEffect, useState } from 'react';
import { FACTORY_TOKEN_STORAGE_KEY } from '@/api/factory-api';

export function useFactoryToken(): [string, (token: string) => void] {
  const [token, setToken] = useState(process.env.NEXT_PUBLIC_FACTORY_API_TOKEN ?? '');
  useEffect(() => {
    try {
      const stored = sessionStorage.getItem(FACTORY_TOKEN_STORAGE_KEY);
      if (stored) setToken(stored);
    } catch { /* storage blocked */ }
  }, []);
  const update = (next: string) => {
    setToken(next);
    try {
      if (next) sessionStorage.setItem(FACTORY_TOKEN_STORAGE_KEY, next);
      else sessionStorage.removeItem(FACTORY_TOKEN_STORAGE_KEY);
    } catch { /* storage blocked */ }
  };
  return [token, update];
}
