'use client';
// FILE: src/components/Providers.tsx
// Global client providers mounted once in the root layout: the theme (the
// factory sidebar toggles it) and toasts (run actions report through them).
import type { ReactNode } from 'react';
import { ThemeProvider } from '../context/theme/ThemeProvider';
import { ToastProvider } from './ui/Toast';

export function Providers({ children }: { children: ReactNode }) {
  return (
    <ThemeProvider>
      <ToastProvider>{children}</ToastProvider>
    </ThemeProvider>
  );
}

export default Providers;
