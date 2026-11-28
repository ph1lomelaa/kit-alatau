'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { ButtonLink, Container } from '@/components/ui';
import s from './SiteHeader.module.css';

const NAV = [
  { href: '/programs', label: 'Программы' },
  { href: '/schedule', label: 'Расписание' },
  { href: '/coaches', label: 'Тренеры' },
  { href: '/prices', label: 'Цены' },
  { href: '/contacts', label: 'Контакты' },
];

export function SiteHeader() {
  const pathname = usePathname();

  const links = NAV.map((item) => (
    <Link
      key={item.href}
      href={item.href}
      className={`${s.navLink} ${pathname === item.href ? s.navLinkActive : ''}`}
      aria-current={pathname === item.href ? 'page' : undefined}
    >
      {item.label}
    </Link>
  ));

  return (
    <>
      <header className={s.header}>
        <Container className={s.inner}>
          <Link href="/" className={s.logo}>
            <span className={s.logoMark}>KTT</span>
            <span className={s.logoFull}> · Kazakhstan Top Team</span>
          </Link>

          <nav className={s.nav} aria-label="Основная навигация">
            {links}
          </nav>

          <div className={s.actions}>
            <ButtonLink href="/app" variant="ghost">
              Кабинет
            </ButtonLink>
            <ButtonLink href="/#trial">Пробная</ButtonLink>
          </div>
        </Container>
      </header>

      <Container>
        <nav className={s.mobileNav} aria-label="Разделы сайта">
          {links}
        </nav>
      </Container>
    </>
  );
}
