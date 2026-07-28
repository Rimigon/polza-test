import { Pool } from "pg";

// Single shared connection pool — created once per server lifecycle.
// In dev (Next.js hot-reload) `globalThis` prevents pool sprawl across reloads.
const globalForPg = globalThis as unknown as { pgPool?: Pool };

export const pool =
  globalForPg.pgPool ??
  new Pool({
    connectionString: process.env.DATABASE_URL,
    // Supabase / pooled PG endpoints want a small max; local PG is fine with 10.
    max: 10,
    idleTimeoutMillis: 30_000,
  });

if (process.env.NODE_ENV !== "production") globalForPg.pgPool = pool;

export type Company = {
  id: string;
  name: string;
  category: string;
  city: string;
  rating: number | null;
  reviews_count: number;
  site: string | null;
};

export type CityCount = { city: string; count: number };

/**
 * Server-side query for the /companies page.
 * - `q`    : sub-string search on name (ILIKE), empty = no filter
 * - `city` : exact city, empty = all cities
 * - Uses parameterized SQL — no string interpolation, no injection surface.
 * - LIMIT 100 to keep the page snappy on a 1000-row table.
 */
export async function findCompanies(opts: {
  q?: string;
  city?: string;
  limit?: number;
}): Promise<Company[]> {
  const q = (opts.q ?? "").trim();
  const city = (opts.city ?? "").trim();
  const limit = Math.min(opts.limit ?? 100, 200);

  const where: string[] = [];
  const params: unknown[] = [];
  if (q) {
    params.push(`%${q.replace(/[%_]/g, (m) => "\\" + m)}%`);
    where.push(`name ILIKE $${params.length}`);
  }
  if (city) {
    params.push(city);
    where.push(`city = $${params.length}`);
  }
  const whereSql = where.length ? `WHERE ${where.join(" AND ")}` : "";
  params.push(limit);

  const { rows } = await pool.query<Company>(
    `SELECT id, name, category, city, rating, reviews_count, site
       FROM companies
       ${whereSql}
       ORDER BY reviews_count DESC NULLS LAST, name
       LIMIT $${params.length}`,
    params
  );
  // pg returns NUMERIC as a string by default; coerce to a JS number.
  return rows.map((r) => ({ ...r, rating: r.rating === null ? null : Number(r.rating) }));
}

export async function listCities(): Promise<CityCount[]> {
  const { rows } = await pool.query<CityCount>(
    `SELECT city, count(*)::int AS count
       FROM companies
       GROUP BY city
       ORDER BY count DESC, city`
  );
  return rows;
}