import { SiteFooter } from '@/components/public/SiteFooter';
import { SiteHeader } from '@/components/public/SiteHeader';

/**
 * Витрина. Серверные компоненты и статическая генерация — ради SEO:
 * клуб должен находиться по запросу «джиу-джитсу Алматы», а SPA отдаёт
 * поисковику пустую страницу.
 */
export default function PublicLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <a className="skip-link" href="#main">
        К основному содержанию
      </a>
      <SiteHeader />
      <main id="main">{children}</main>
      <SiteFooter />
    </>
  );
}
