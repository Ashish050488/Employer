// FILE: src/app/page.tsx
// The product is the Task Factory, so the site root opens it.
import { redirect } from 'next/navigation';

export default function HomePage() {
  redirect('/factory');
}
