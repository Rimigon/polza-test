import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "Polza — компании",
  description: "Тестовое: каталог компаний из Postgres",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="ru">
      <body>
        <header className="site-header">
          <Link href="/companies" className="brand">Polza · компании</Link>
        </header>
        <main className="container">{children}</main>
      </body>
    </html>
  );
}