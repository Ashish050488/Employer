import type { Metadata } from 'next';
import { Suspense } from 'react';
import ApplicationStatusClient from '@/components/apply/ApplicationStatusClient';

export const metadata: Metadata = {
  title: 'Application Status & Withdrawal',
  robots: { index: false, follow: false },
};

export default function ApplicationStatusPage() {
  return (
    <Suspense fallback={null}>
      <ApplicationStatusClient />
    </Suspense>
  );
}
