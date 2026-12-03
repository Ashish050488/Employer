// FILE: src/lib/server-api/flags.ts
// Server reads of the public feature flags (/api/public/flags).
import { publicServerFetch } from '../public-server-fetch';

export interface PublicFlags {
  publicApplyEnabled: boolean;
}

const FLAGS_REVALIDATE = 30;

export async function getPublicFlagsServer(): Promise<PublicFlags> {
  try {
    const body = await publicServerFetch<{ data?: Partial<PublicFlags> }>('/public/flags', FLAGS_REVALIDATE);
    return { publicApplyEnabled: body.data?.publicApplyEnabled !== false };
  } catch {
    return { publicApplyEnabled: true };
  }
}
