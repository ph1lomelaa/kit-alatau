'use client';

import Link from 'next/link';
import { AuthGate } from '@/components/student/AuthGate';
import { Empty, k, View } from '@/components/student/kit';
import { useAuth } from '@/lib/auth';

/**
 * Панель видят только тренер и владелец.
 *
 * Это удобство, а не защита: настоящая проверка прав — в зависимостях
 * FastAPI. Ученик, дошедший сюда по прямой ссылке, всё равно получит
 * от API 403 на каждый запрос.
 */
export function StaffGate({ children }: { children: React.ReactNode }) {
  return (
    <AuthGate>
      <RoleCheck>{children}</RoleCheck>
    </AuthGate>
  );
}

function RoleCheck({ children }: { children: React.ReactNode }) {
  const { me } = useAuth();
  if (!me) return null;

  if (me.user.role === 'student') {
    return (
      <View>
        <Empty
          title="Это панель тренера"
          action={
            <Link href="/app" className={k.link}>
              В кабинет ученика ›
            </Link>
          }
        >
          Она доступна только тренерам и владельцу клуба.
        </Empty>
      </View>
    );
  }

  return <>{children}</>;
}
