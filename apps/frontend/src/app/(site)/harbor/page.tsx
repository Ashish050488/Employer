// FILE: src/app/(site)/harbor/page.tsx
// Hackathon Track 1 showcase: the Harbor task-generation pipeline for
// pallets/click and the evidence that every task is valid (nop scores 0.0,
// oracle scores 1.0, repeatably).
//
// Streaming: the small evidence + mutation reports are read up front so the
// hero and pipeline render immediately; the task folders (instruction, patch,
// tests) are read inside a Suspense boundary and stream in behind a skeleton.

import { Suspense } from 'react';
import type { Metadata } from 'next';
import LandingFooter from '@/components/landing/LandingFooter';
import LandingNav from '@/components/landing/LandingNav';
import HarborHero from '@/components/harbor/HarborHero';
import HarborPipelineFlow from '@/components/harbor/HarborPipelineFlow';
import HarborTaskSection from '@/components/harbor/HarborTaskSection';
import HarborTaskSkeleton from '@/components/harbor/HarborTaskSkeleton';
import { loadHarborEvidence, loadHarborMutationReport } from '@/components/harbor/load-harbor-state';

export const dynamic = 'force-dynamic';

export const metadata: Metadata = {
  title: 'Harbor Track 1 Tasks',
  description:
    'Generated Harbor 0.25.x coding tasks, reference patches, and fail-to-pass verification evidence for pallets/click.',
};

export default async function HarborPage() {
  const [evidence, mutationReport] = await Promise.all([loadHarborEvidence(), loadHarborMutationReport()]);

  return (
    <div className="hm-root harbor-page min-h-screen bg-[#09090B] text-zinc-100">
      <div className="harbor-ambient" aria-hidden />
      <div className="harbor-glow" aria-hidden />
      <LandingNav />
      <main className="mx-auto w-full max-w-6xl px-6 pt-32 pb-24">
        <HarborHero evidence={evidence} />
        <HarborPipelineFlow evidence={evidence} />
        <Suspense fallback={<HarborTaskSkeleton />}>
          <HarborTaskSection evidence={evidence} mutationReport={mutationReport} />
        </Suspense>
      </main>
      <LandingFooter />
    </div>
  );
}
