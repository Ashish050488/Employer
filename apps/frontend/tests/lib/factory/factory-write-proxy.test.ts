// @vitest-environment node
import { afterEach, describe, expect, it, vi } from 'vitest';
import { forwardFactoryWrite, getServerFactoryApiUrl, isSameOriginRequest, MAXIMUM_WRITE_BODY_BYTES } from '@/lib/factory/factory-write-proxy';

const ENVIRONMENT = { FACTORY_API_URL: 'http://factory.internal:8000/', FACTORY_API_TOKEN: 'server-secret' };

function buildRequest(headers: Record<string, string> = {}, body = '{"kind":"generate"}'): Request {
  return new Request('http://dashboard.test/api/factory/runs', {
    method: 'POST',
    headers: { host: 'dashboard.test', 'content-type': 'application/json', ...headers },
    body,
  });
}

function stubUpstream(status = 202, headers: Record<string, string> = {}) {
  const upstream = vi.fn(async () => new Response('{"data":{"runId":"run_1"},"meta":{},"error":null}', {
    status, headers: { 'content-type': 'application/json', ...headers },
  }));
  vi.stubGlobal('fetch', upstream);
  return upstream;
}

afterEach(() => { vi.unstubAllGlobals(); });

describe('factory write proxy', () => {
  it('adds the server-held bearer token and forwards to the service', async () => {
    const upstream = stubUpstream(202, { 'Retry-After': '7' });
    const response = await forwardFactoryWrite(buildRequest({ origin: 'http://dashboard.test', 'idempotency-key': 'key-1' }), '/runs', ENVIRONMENT);
    expect(response.status).toBe(202);
    expect(response.headers.get('Retry-After')).toBe('7');
    const [url, init] = upstream.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe('http://factory.internal:8000/api/v1/runs');
    const sentHeaders = init.headers as Record<string, string>;
    expect(sentHeaders.Authorization).toBe('Bearer server-secret');
    expect(sentHeaders['Idempotency-Key']).toBe('key-1');
    expect(init.body).toBe('{"kind":"generate"}');
  });

  it('rejects a cross-site origin without calling the service', async () => {
    const upstream = stubUpstream();
    const response = await forwardFactoryWrite(buildRequest({ origin: 'https://evil.example' }), '/runs', ENVIRONMENT);
    expect(response.status).toBe(403);
    expect(upstream).not.toHaveBeenCalled();
  });

  it('rejects oversized bodies', async () => {
    stubUpstream();
    const response = await forwardFactoryWrite(buildRequest({}, 'x'.repeat(MAXIMUM_WRITE_BODY_BYTES + 1)), '/runs', ENVIRONMENT);
    expect(response.status).toBe(413);
  });

  it('reports an unreachable service as 502 SERVICE_UNREACHABLE', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new TypeError('connect ECONNREFUSED'); }));
    const response = await forwardFactoryWrite(buildRequest(), '/runs', ENVIRONMENT);
    expect(response.status).toBe(502);
    expect((await response.json()).error.code).toBe('SERVICE_UNREACHABLE');
  });

  it('omits Authorization when no server token is configured', async () => {
    const upstream = stubUpstream();
    await forwardFactoryWrite(buildRequest(), '/runs', { FACTORY_API_URL: 'http://factory.internal:8000' });
    const [, init] = upstream.mock.calls[0] as unknown as [string, RequestInit];
    expect((init.headers as Record<string, string>).Authorization).toBeUndefined();
  });

  it('treats a missing Origin as a non-browser client and a matching host as same-origin', () => {
    expect(isSameOriginRequest(buildRequest())).toBe(true);
    expect(isSameOriginRequest(buildRequest({ origin: 'http://dashboard.test' }))).toBe(true);
    expect(isSameOriginRequest(buildRequest({ origin: 'not a url' }))).toBe(false);
  });

  it('falls back from FACTORY_API_URL to the public URL, then localhost', () => {
    expect(getServerFactoryApiUrl({ NEXT_PUBLIC_FACTORY_API_URL: 'http://public:8000/' })).toBe('http://public:8000');
    expect(getServerFactoryApiUrl({})).toBe('http://localhost:8000');
  });
});
