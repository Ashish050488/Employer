'use client';

import { DEMO_COOKIE_NAME, handleDemoEmployerRequest } from './employer-demo-store';

export function isDemoModeClient(): boolean {
  if (typeof document === 'undefined') return false;
  return document.cookie
    .split(';')
    .some((part) => part.trim() === `${DEMO_COOKIE_NAME}=1`);
}

export function enableDemoCookieClient(): void {
  if (typeof document === 'undefined') return;
  document.cookie = `${DEMO_COOKIE_NAME}=1; path=/; max-age=604800; SameSite=Lax`;
}

export function clearDemoCookieClient(): void {
  if (typeof document === 'undefined') return;
  document.cookie = `${DEMO_COOKIE_NAME}=; path=/; max-age=0; SameSite=Lax`;
}

const SHIM_KEY = '__jobmeshDemoFetchInstalled';

export function installDemoFetchShim(): void {
  if (typeof window === 'undefined') return;
  const win = window as unknown as Record<string, unknown>;
  if (win[SHIM_KEY]) return;
  win[SHIM_KEY] = true;

  const originalFetch = window.fetch.bind(window);
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
    if (!isDemoModeClient()) {
      return originalFetch(input, init);
    }

    const rawUrl =
      typeof input === 'string'
        ? input
        : input instanceof URL
          ? input.toString()
          : input.url;

    let pathnameAndQuery = '';
    if (rawUrl.startsWith('/api/employer')) {
      pathnameAndQuery = rawUrl.slice('/api'.length);
    } else if (rawUrl.startsWith(window.location.origin + '/api/employer')) {
      pathnameAndQuery = rawUrl.slice((window.location.origin + '/api').length);
    }

    if (!pathnameAndQuery) {
      return originalFetch(input, init);
    }

    const method = (init?.method ?? (input instanceof Request ? input.method : 'GET')).toUpperCase();
    if (pathnameAndQuery === '/employer/auth/logout' && method === 'POST') {
      clearDemoCookieClient();
      return new Response(JSON.stringify({ success: true }), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    }

    let body: Record<string, unknown> | null = null;
    if (typeof init?.body === 'string') {
      try {
        body = JSON.parse(init.body) as Record<string, unknown>;
      } catch {
        body = null;
      }
    }

    const result = handleDemoEmployerRequest(method, pathnameAndQuery, body);
    return new Response(JSON.stringify(result.data), {
      status: result.status,
      headers: { 'Content-Type': 'application/json' },
    });
  };
}
