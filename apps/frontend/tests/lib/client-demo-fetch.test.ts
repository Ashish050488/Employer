// Demo mode must answer employer API calls in the browser even when
// NEXT_PUBLIC_API_URL points the frontend straight at the backend origin
// (e.g. http://localhost:3000). Before the fix, only same-origin /api URLs were
// intercepted, so the dashboard called a backend that demo mode never starts.

import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const BACKEND_ORIGIN = 'http://localhost:3000';
const SHIM_KEY = '__jobmeshDemoFetchInstalled';

describe('installDemoFetchShim', () => {
  let originalFetch: typeof window.fetch;
  let networkFetch: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    vi.resetModules();
    vi.stubEnv('NEXT_PUBLIC_API_URL', BACKEND_ORIGIN);
    vi.stubEnv('NEXT_PUBLIC_API_BASE_URL', '/api');
    originalFetch = window.fetch;
    networkFetch = vi.fn(async () => new Response('{}', { status: 503 }));
    window.fetch = networkFetch as unknown as typeof window.fetch;
    delete (window as unknown as Record<string, unknown>)[SHIM_KEY];
  });

  afterEach(() => {
    window.fetch = originalFetch;
    vi.unstubAllEnvs();
    document.cookie = 'jm_demo_employer=; path=/; max-age=0';
  });

  async function installShimInDemoMode() {
    const shim = await import('@/lib/demo/client-demo-fetch');
    shim.enableDemoCookieClient();
    shim.installDemoFetchShim();
  }

  it('serves the dashboard summary from the demo store when calling the backend origin', async () => {
    await installShimInDemoMode();

    const response = await window.fetch(`${BACKEND_ORIGIN}/api/employer/dashboard/summary`);

    expect(response.status).toBe(200);
    const body = await response.json();
    expect(body.data).toBeTruthy();
    expect(networkFetch).not.toHaveBeenCalled();
  });

  it('still serves same-origin /api/employer requests from the demo store', async () => {
    await installShimInDemoMode();

    const response = await window.fetch('/api/employer/dashboard/activity');

    expect(response.status).toBe(200);
    expect(networkFetch).not.toHaveBeenCalled();
  });

  it('passes non-employer requests through to the network', async () => {
    await installShimInDemoMode();

    await window.fetch(`${BACKEND_ORIGIN}/api/public/flags`);

    expect(networkFetch).toHaveBeenCalledTimes(1);
  });
});
