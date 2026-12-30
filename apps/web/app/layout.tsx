import type { Metadata } from 'next';
import Script from 'next/script';
import './globals.css';

export const metadata: Metadata = {
  title: 'MALTERA BLACKLIST · Склеп Мальтеры',
  description: 'Склеп Мальтеры — мрачный загробный мир MALTERA BLACKLIST: архив подтверждённых свидетельств, тени мошенников и хранители правды.',
  robots: { index: false, follow: false, noarchive: true },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ru">
      <body>
        <Script src="https://telegram.org/js/telegram-web-app.js" strategy="beforeInteractive" />
        {children}
      </body>
    </html>
  );
}
