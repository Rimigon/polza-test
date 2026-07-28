import Link from "next/link";
import { findCompanies, listCities } from "@/lib/db";

type SP = { q?: string; city?: string };

// Always render on the server against the live DB (no static prerender).
export const dynamic = "force-dynamic";

// Server Component — runs on the server, hits Postgres directly.
// No client JS: the <form> uses method=GET so the browser just navigates
// with query params and the page re-renders server-side.
export default async function CompaniesPage({ searchParams }: { searchParams: SP }) {
  const q = (searchParams.q ?? "").trim();
  const city = (searchParams.city ?? "").trim();

  // Run both queries in parallel.
  const [companies, cities] = await Promise.all([
    findCompanies({ q, city }),
    listCities(),
  ]);

  return (
    <>
      <section className="toolbar">
        <form action="/companies" method="get" role="search" aria-label="Поиск компаний">
          <input
            type="search"
            name="q"
            defaultValue={q}
            placeholder="Поиск по названию…"
            aria-label="Поиск по названию"
            autoFocus
          />
          <select name="city" defaultValue={city} aria-label="Город">
            <option value="">Все города</option>
            {cities.map((c) => (
              <option key={c.city} value={c.city}>
                {c.city} ({c.count})
              </option>
            ))}
          </select>
          <button type="submit">Применить</button>
          {(q || city) && (
            <Link href="/companies" className="reset">сбросить</Link>
          )}
          <span className="meta">найдено: {companies.length}</span>
        </form>
      </section>

      {companies.length === 0 ? (
        <div className="empty">
          Ничего не найдено. Попробуйте изменить запрос или&nbsp;
          <Link href="/companies">сбросить фильтры</Link>.
        </div>
      ) : (
        <table className="companies">
          <thead>
            <tr>
              <th>Компания</th>
              <th>Город</th>
              <th>Категория</th>
              <th>Рейтинг</th>
              <th>Отзывы</th>
              <th>Сайт</th>
            </tr>
          </thead>
          <tbody>
            {companies.map((c) => (
              <tr key={c.id}>
                <td>
                  <div className="name">{c.name}</div>
                  <div className="sub">{c.id}</div>
                </td>
                <td>{c.city}</td>
                <td><span className="badge">{c.category}</span></td>
                <td className="rating">
                  {c.rating === null ? (
                    <span className="muted">—</span>
                  ) : (
                    <>
                      <span className="stars">{"★".repeat(Math.round(c.rating))}</span>{" "}
                      {c.rating.toFixed(1)}
                    </>
                  )}
                </td>
                <td className="rating">{c.reviews_count}</td>
                <td>
                  {c.site ? (
                    <a className="site-link" href={c.site} target="_blank" rel="noreferrer noopener">
                      {c.site.replace(/^https?:\/\//, "").replace(/\/$/, "")}
                    </a>
                  ) : (
                    <span className="muted">—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </>
  );
}