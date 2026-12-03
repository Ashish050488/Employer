// FILE: src/app/(site)/hire/page.tsx
// The old pitch URL. The pitch is the homepage now; keep inbound links working.
import { permanentRedirect } from 'next/navigation';

export default function HireRedirect() {
  permanentRedirect('/');
}
