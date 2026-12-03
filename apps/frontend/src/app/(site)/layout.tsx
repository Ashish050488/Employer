// FILE: src/app/(site)/layout.tsx
// Public marketing + legal pages. No session, no app shell: the homepage brings
// its own landing chrome and the legal pages are plain documents.
export default function SiteLayout({ children }: { children: React.ReactNode }) {
  return <main>{children}</main>;
}
