'use client';

import { ICON, TabShell, type Tab } from '@/components/student/AppShell';
import type { StudentList } from '@/lib/types';
import { useApi } from '@/lib/useApi';

/**
 * Панель тренера по прототипу v2.2: телефон в руке у ковра, а не стол с таблицами.
 * QR — по центру и крупнее, как чек-ин у ученика. Сводные таблицы для компьютера
 * появятся вместе со статистикой владельца (этап 17).
 */
export function AdminShell({ children }: { children: React.ReactNode }) {
  // Счётчик на «Ученики» — сколько поясов ждут проверки тренера.
  const list = useApi<StudentList>('/admin/students?limit=200');
  const toCheck = list.data?.items.filter((s) => s.belts.some((b) => b.self_reported)).length ?? 0;

  const tabs: Tab[] = [
    { href: '/admin', label: 'Сегодня', icon: ICON.home, match: ['/admin'] },
    { href: '/admin/students', label: 'Ученики', icon: ICON.users, badge: toCheck },
    { href: '/admin/qr', label: 'QR', icon: ICON.scan, main: true },
    { href: '/admin/club', label: 'Клуб', icon: ICON.club },
    { href: '/admin/more', label: 'Ещё', icon: ICON.chart },
  ];
  return (
    <TabShell tabs={tabs} label="Разделы панели">
      {children}
    </TabShell>
  );
}
