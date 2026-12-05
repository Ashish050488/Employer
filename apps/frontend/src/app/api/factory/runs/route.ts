// FILE: src/app/api/factory/runs/route.ts
// POST /api/factory/runs → service POST /api/v1/runs, with the server-held token.
import { forwardFactoryWrite } from '@/lib/factory/factory-write-proxy';

export const dynamic = 'force-dynamic';

export async function POST(request: Request): Promise<Response> {
  return forwardFactoryWrite(request, '/runs');
}
