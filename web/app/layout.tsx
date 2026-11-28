import type { Metadata, Viewport } from 'next';
import { Geologica } from 'next/font/google';
import '@/styles/globals.css';

/* Одно семейство, контраст только по весу — стратегия референса.
   Geologica — переменный шрифт: один файл на все веса. cyrillic-ext
   обязателен: в нём казахские ә ғ қ ң ө ұ ү һ і. display: 'swap' —
   текст читается, пока шрифт едет по мобильному интернету. */
const geologica = Geologica({
  subsets: ['latin', 'cyrillic', 'cyrillic-ext'],
  variable: '--font-body-loaded',
  display: 'swap',
});

export const metadata: Metadata = {
  metadataBase: new URL('https://kazakhstantopteam.kz'),
  title: {
    default: 'Kazakhstan Top Team — джиу-джитсу и грэпплинг в Алматы',
    template: '%s · Kazakhstan Top Team',
  },
  description:
    'Клуб бразильского джиу-джитсу и грэпплинга в Алматы. Детские и взрослые группы, ' +
    'программа по поясам, аттестации. Мкр Мамыр-7, 21. Первая тренировка бесплатно.',
  keywords: ['джиу-джитсу Алматы', 'BJJ Алматы', 'грэпплинг Алматы', 'единоборства для детей Алматы'],
  openGraph: {
    type: 'website',
    locale: 'ru_KZ',
    siteName: 'Kazakhstan Top Team',
  },
  robots: { index: true, follow: true },
};

export const viewport: Viewport = {
  // Цвет строки браузера на телефоне — под белую шапку (светлая палитра).
  themeColor: '#FFFFFF',
  width: 'device-width',
  initialScale: 1,
  viewportFit: 'cover',
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru" className={geologica.variable}>
      <body>{children}</body>
    </html>
  );
}
