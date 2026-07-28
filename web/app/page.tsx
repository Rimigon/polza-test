import Link from "next/link";

export default function HomePage() {
  return (
    <div className="empty" style={{ maxWidth: 560, margin: "60px auto" }}>
      <h1 style={{ marginTop: 0 }}>Polza — каталог компаний</h1>
      <p>Тестовое задание, Task 2. Серверная страница, данные из Postgres.</p>
      <p>
        <Link href="/companies" className="site-link">→ Открыть /companies</Link>
      </p>
    </div>
  );
}