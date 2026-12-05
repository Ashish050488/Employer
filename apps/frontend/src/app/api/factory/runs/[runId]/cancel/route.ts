// FILE: src/app/api/factory/runs/[runId]/cancel/route.ts
// POST /api/factory/runs/:runId/cancel → service cancel, with the server-held token.
import { forwardFactoryWrite } from '@/lib/factory/factory-write-proxy';

export const dynamic = 'force-dynamic';

const RUN_ID_PATTERN = /^run_[0-9a-f]{32}$/;

export async function POST(request: Request, context: { params: Promise<{ runId: string }> }): Promise<Response> {
  const { runId } = await context.params;
  if (!RUN_ID_PATTERN.test(runId)) {
    return Response.json({ data: null, meta: {}, error: { code: 'RUN_NOT_FOUND', message: 'Unknown run id.' } }, { status: 404 });
  }
  return forwardFactoryWrite(request, `/runs/${runId}/cancel`);
}
