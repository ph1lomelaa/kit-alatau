// Браузер ходит в /api/* на тот же хост, что и сайт; проксирует обработчик
// app/api/[...path]/route.ts (а не rewrite — тот теряет IP клиента). Так сайт
// работает с телефона по IP компьютера в Wi-Fi, и кука refresh остаётся first-party.

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,

  // Значок dev-режима в углу закрывает нижнюю навигацию на телефоне.
  devIndicators: false,

  // Dev-сервер пускает HMR только с localhost. Телефон в той же сети
  // открывает сайт по IP — разрешаем частные диапазоны.
  allowedDevOrigins: ['192.168.*.*', '10.*.*.*', '172.*.*.*', '*.local'],

  // Витрина статическая ради SEO, поэтому картинки идут через next/image
  // с обязательным WebP: hero на весь экран иначе убьёт мобильный интернет.
  images: {
    formats: ['image/avif', 'image/webp'],
    remotePatterns: [{ protocol: 'https', hostname: '**' }],
  },

  async headers() {
    return [
      {
        source: '/:path*',
        headers: [
          { key: 'X-Content-Type-Options', value: 'nosniff' },
          { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
          { key: 'X-Frame-Options', value: 'DENY' },
        ],
      },
    ];
  },
};

export default nextConfig;
