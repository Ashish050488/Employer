// FILE: src/app/(factory)/factory/runs/[runId]/page.tsx
// Live console for one run. Entirely client-driven (SSE), so the server only
// passes the id through.
import RunConsole from '@/components/factory/runs/RunConsole';

type Params = Promise<{ runId: string }>;

export async function generateMetadata({ params }: { params: Params }) {
  const { runId } = await params;
  return { title: `Run ${decodeURIComponent(runId).slice(0, 8)}` };
}

export default async function FactoryRunPage({ params }: { params: Params }) {
  const { runId } = await params;
  return <RunConsole runId={decodeURIComponent(runId)} />;
}
