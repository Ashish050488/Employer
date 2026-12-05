// FILE: src/lib/factory/factory-write-proxy.ts
// Server-only forwarding for Task Factory write calls (start / cancel runs).
// The bearer token lives in FACTORY_API_TOKEN (no NEXT_PUBLIC_ prefix), so it
// is read on the server at request time and never inlined into client JS.
// Imported only by route handlers under src/app/api/factory/.

const DEFAULT_FACTORY_API_URL = 'http://localhost:8000';
/** Run requests are a few hundred bytes; anything far larger is not ours. */
export const MAXIMUM_WRITE_BODY_BYTES = 16 * 1024;
const FORWARDED_RESPONSE_HEADERS = ['Retry-After', 'Location', 'X-Request-ID'];

interface ProxyEnvironment {
  [name: string]: string | undefined;
  FACTORY_API_URL?: string;
  NEXT_PUBLIC_FACTORY_API_URL?: string;
  FACTORY_API_TOKEN?: string;
}

export function getServerFactoryApiUrl(environment: ProxyEnvironment = process.env): string {
  const baseUrl = environment.FACTORY_API_URL || environment.NEXT_PUBLIC_FACTORY_API_URL || DEFAULT_FACTORY_API_URL;
  return baseUrl.replace(/\/$/, '');
}

function errorResponse(status: number, code: string, message: string): Response {
  return Response.json({ data: null, meta: {}, error: { code, message } }, { status });
}

/**
 * Browsers always send Origin on a POST fetch. A cross-site page posting here
 * would carry its own origin, so reject any Origin whose host is not ours
 * (CSRF guard: this route adds a credential the caller does not hold).
 */
export function isSameOriginRequest(request: Request): boolean {
  const origin = request.headers.get('origin');
  if (!origin) return true; // non-browser client: no ambient credentials to abuse
  const requestHost = request.headers.get('x-forwarded-host') ?? request.headers.get('host') ?? new URL(request.url).host;
  try {
    return new URL(origin).host === requestHost;
  } catch {
    return false;
  }
}

/** Forwards a POST to `/api/v1${servicePath}` with the server-held bearer token. */
export async function forwardFactoryWrite(
  request: Request,
  servicePath: string,
  environment: ProxyEnvironment = process.env,
): Promise<Response> {
  if (!isSameOriginRequest(request)) return errorResponse(403, 'FORBIDDEN', 'Cross-origin requests are not allowed.');

  const body = await request.text();
  if (new TextEncoder().encode(body).byteLength > MAXIMUM_WRITE_BODY_BYTES) {
    return errorResponse(413, 'PAYLOAD_TOO_LARGE', 'The request body is too large.');
  }

  const headers: Record<string, string> = { Accept: 'application/json' };
  if (body) headers['Content-Type'] = 'application/json';
  const idempotencyKey = request.headers.get('idempotency-key');
  if (idempotencyKey) headers['Idempotency-Key'] = idempotencyKey;
  if (environment.FACTORY_API_TOKEN) headers.Authorization = `Bearer ${environment.FACTORY_API_TOKEN}`;

  let upstream: Response;
  try {
    upstream = await fetch(`${getServerFactoryApiUrl(environment)}/api/v1${servicePath}`, {
      method: 'POST',
      headers,
      body: body || undefined,
      cache: 'no-store',
      signal: AbortSignal.timeout(15_000),
    });
  } catch {
    return errorResponse(502, 'SERVICE_UNREACHABLE', 'The Task Factory service is not reachable.');
  }

  const responseHeaders = new Headers({ 'Content-Type': upstream.headers.get('content-type') ?? 'application/json' });
  for (const name of FORWARDED_RESPONSE_HEADERS) {
    const value = upstream.headers.get(name);
    if (value) responseHeaders.set(name, value);
  }
  return new Response(await upstream.text(), { status: upstream.status, headers: responseHeaders });
}
