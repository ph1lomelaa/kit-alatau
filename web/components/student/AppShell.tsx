'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { ToastProvider } from './kit';
import s from './shell.module.css';

export const ICON = {
  home: <path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" strokeLinejoin="round" />,
  path: (
    <>
      <circle cx="12" cy="12" r="8" />
      <path d="M12 4a8 8 0 0 1 8 8" strokeLinecap="round" />
    </>
  ),
  scan: (
    <path
      d="M4 8V5a1 1 0 0 1 1-1h3M16 4h3a1 1 0 0 1 1 1v3M20 16v3a1 1 0 0 1-1 1h-3M8 20H5a1 1 0 0 1-1-1v-3M8 12h8"
      strokeLinecap="round"
      strokeWidth="2.2"
    />
  ),
  book: (
    <path
      d="M4 5h6a2 2 0 0 1 2 2v12a2 2 0 0 0-2-2H4zM20 5h-6a2 2 0 0 0-2 2v12a2 2 0 0 1 2-2h6z"
      strokeLinejoin="round"
    />
  ),
  club: (
    <>
      <path d="M4 9l8-5 8 5v10a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z" strokeLinejoin="round" />
      <path d="M9 20v-6h6v6" />
    </>
  ),
  users: (
    <>
      <circle cx="9" cy="8" r="3.5" />
      <path d="M2 20c.8-3.5 3.4-5 7-5s6.2 1.5 7 5M16 4.5a3.5 3.5 0 0 1 0 7M18 15c2 .6 3.4 2.2 4 5" />
    </>
  ),
  chart: <path d="M4 20V10M10 20V4M16 20v-7M22 20H2" strokeLinecap="round" />,
};

export interface Tab {
  href: string;
  label: string;
  icon: React.ReactNode;
  /** Центральная крупная кнопка (Чек-ин у ученика, QR у тренера). */
  main?: boolean;
  /** Пути, на которых вкладка подсвечена; по умолчанию — всё, что начинается с href. */
  match?: string[];
  badge?: number;
}

/** Оболочка с нижним меню — общая для кабинета ученика и панели тренера. */
export function TabShell({ tabs, label, children }: { tabs: Tab[]; label: string; children: React.ReactNode }) {
  const pathname = usePathname();
  return (
    <ToastProvider>
      <div className={s.shell}>
        <main className={s.content}>{children}</main>
        <nav className={s.tabbar} aria-label={label}>
          {tabs.map((tab) => {
            const active = tab.match ? tab.match.includes(pathname) : pathname.startsWith(tab.href);
            const svg = (
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
                {tab.icon}
              </svg>
            );
            return (
              <Link
                key={tab.href}
                href={tab.href}
                aria-current={active ? 'page' : undefined}
                className={`${s.tab} ${tab.main ? s.tabMain : ''}`}
              >
                {tab.badge ? <span className={s.badge}>{tab.badge}</span> : null}
                {tab.main ? <span className={s.disc}>{svg}</span> : svg}
                {tab.label}
              </Link>
            );
          })}
        </nav>
      </div>
    </ToastProvider>
  );
}

/** Чек-ин по центру и крупнее: самое частое действие, его делают стоя в дверях зала. */
const STUDENT_TABS: Tab[] = [
  { href: '/app', label: 'Главная', icon: ICON.home, match: ['/app', '/app/profile', '/app/schedule'] },
  { href: '/app/path', label: 'Путь', icon: ICON.path },
  { href: '/app/checkin', label: 'Чек-ин', icon: ICON.scan, main: true },
  { href: '/app/programs', label: 'Программы', icon: ICON.book },
  { href: '/app/club', label: 'Клуб', icon: ICON.club },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  return (
    <TabShell tabs={STUDENT_TABS} label="Разделы кабинета">
      {children}
    </TabShell>
  );
}
