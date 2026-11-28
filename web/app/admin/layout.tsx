'use client';

import { AdminShell } from '@/components/admin/AdminShell';
import { StaffGate } from '@/components/admin/StaffGate';
import { AuthProvider } from '@/lib/auth';

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <div data-app>
      <AuthProvider>
        <StaffGate>
          <AdminShell>{children}</AdminShell>
        </StaffGate>
      </AuthProvider>
    </div>
  );
}
