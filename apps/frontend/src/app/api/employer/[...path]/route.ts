import { NextRequest, NextResponse } from 'next/server';
import {
  DEMO_COOKIE_NAME,
  getDemoState,
  handleDemoEmployerRequest,
} from '@/lib/demo/employer-demo-store';

const BACKEND_ORIGIN = (
  process.env.SERVER_API_ORIGIN ??
  process.env.DEV_API_PROXY_ORIGIN ??
  'http://localhost:3000'
).replace(/\/$/, '');

async function handleRequest(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> },
) {
  const { path } = await context.params;
  const subPath = `/employer/${path.join('/')}`;
  const query = req.nextUrl.search;
  const pathWithQuery = `${subPath}${query}`;

  if (subPath === '/employer/auth/demo' && req.method === 'POST') {
    const state = getDemoState();
    const res = NextResponse.json({
      employerUser: state.employerUser,
      company: state.company,
      demo: true,
    });
    res.cookies.set(DEMO_COOKIE_NAME, '1', {
      path: '/',
      httpOnly: false,
      sameSite: 'lax',
      maxAge: 60 * 60 * 24 * 7,
    });
    return res;
  }

  const isDemo = req.cookies.get(DEMO_COOKIE_NAME)?.value === '1';

  if (subPath === '/employer/auth/logout' && req.method === 'POST' && isDemo) {
    const res = NextResponse.json({ success: true });
    res.cookies.delete(DEMO_COOKIE_NAME);
    return res;
  }

  if (isDemo) {
    let body: Record<string, unknown> | null = null;
    if (req.method !== 'GET' && req.method !== 'HEAD') {
      body = (await req.json().catch(() => null)) as Record<string, unknown> | null;
    }
    const result = handleDemoEmployerRequest(req.method, pathWithQuery, body);
    return NextResponse.json(result.data, { status: result.status });
  }

  // Non-demo requests forward transparently to the Express backend when running.
  const targetUrl = `${BACKEND_ORIGIN}/api${pathWithQuery}`;
  const headers = new Headers();
  const cookieHeader = req.headers.get('cookie');
  if (cookieHeader) headers.set('cookie', cookieHeader);
  const contentType = req.headers.get('content-type');
  if (contentType) headers.set('content-type', contentType);

  let rawBody: ArrayBuffer | undefined;
  if (req.method !== 'GET' && req.method !== 'HEAD') {
    rawBody = await req.arrayBuffer();
  }

  try {
    const upstream = await fetch(targetUrl, {
      method: req.method,
      headers,
      body: rawBody,
      cache: 'no-store',
    });
    const responseHeaders = new Headers();
    const upstreamType = upstream.headers.get('content-type');
    if (upstreamType) responseHeaders.set('content-type', upstreamType);
    const setCookie = upstream.headers.get('set-cookie');
    if (setCookie) responseHeaders.set('set-cookie', setCookie);

    const payload = await upstream.arrayBuffer();
    return new NextResponse(payload, {
      status: upstream.status,
      headers: responseHeaders,
    });
  } catch {
    return NextResponse.json(
      {
        error: 'Backend API is not running. Use the Demo Account (Prototype) button on /employer/login or start apps/backend.',
        code: 'BACKEND_UNAVAILABLE',
      },
      { status: 503 },
    );
  }
}

export const GET = handleRequest;
export const POST = handleRequest;
export const PATCH = handleRequest;
export const PUT = handleRequest;
export const DELETE = handleRequest;
