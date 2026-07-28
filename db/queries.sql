-- ============================================================================
--  Task 1 — 3 аналитических SQL-запроса
--  Запуск:  psql "$DATABASE_URL" -f db/queries.sql
--           либо вставить целиком в Supabase SQL Editor / любой SQL-клиент
--           (\echo здесь не используется — чистый SQL работает везде)
-- ============================================================================

-- === Q1. Топ-5 категорий по числу компаний ===
SELECT category,
       COUNT(*) AS companies
FROM companies
GROUP BY category
ORDER BY companies DESC, category
LIMIT 5;


-- === Q2. Средний рейтинг по городам среди компаний с 10+ отзывами ===
SELECT city,
       COUNT(*)              AS qualified_companies,
       ROUND(AVG(rating), 2) AS avg_rating
FROM companies
WHERE reviews_count >= 10
  AND rating IS NOT NULL
GROUP BY city
ORDER BY avg_rating DESC, city;


-- === Q3. Доля компаний с сайтом по категориям ===
SELECT category,
       COUNT(*)                                 AS total,
       COUNT(site)                              AS with_site,
       ROUND(100.0 * COUNT(site) / COUNT(*), 1) AS site_share_pct
FROM companies
GROUP BY category
ORDER BY site_share_pct DESC, category;