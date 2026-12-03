// FILE: src/app/sitemap.ts
// The public marketing and legal pages. Careers pages live on the apply host and
// are linked from each company's own site.
import type { MetadataRoute } from 'next';
import { absoluteUrl } from '@/lib/site-url';

const STATIC_PATHS = ['/', '/legal', '/legal/privacy'];

export default function sitemap(): MetadataRoute.Sitemap {
  return STATIC_PATHS.map((path) => ({
    url: absoluteUrl(path),
    changeFrequency: 'weekly',
    priority: path === '/' ? 1 : 0.5,
  }));
}
