// FILE: admin/page.tsx
// Admin home: straight to the employer-access queue, the admin's main job.
import { redirect } from 'next/navigation';

export default function AdminIndexPage() {
  redirect('/admin/employer-access');
}
