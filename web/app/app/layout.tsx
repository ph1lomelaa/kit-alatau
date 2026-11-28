'use client';

import { AppShell } from '@/components/student/AppShell';
import { AuthGate } from '@/components/student/AuthGate';
import { AuthProvider } from '@/lib/auth';

/**
 * Кабинет ученика.
 *
 * Целиком клиентский, в отличие от витрины: здесь нет ничего для поиска,
 * зато есть камера, живые данные и поведение обычного SPA. Server components
 * оставлены витрине, чтобы не тонуть в сложности App Router.
 */
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <div data-app>
      <AuthProvider>
        <AuthGate>
          <AppShell>{children}</AppShell>
        </AuthGate>
      </AuthProvider>
    </div>
  );
}
