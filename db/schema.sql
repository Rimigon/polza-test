-- ============================================================================
--  Polza test — schema for the companies database (Task 1)
--  Target: PostgreSQL 14+  (works on Supabase / stock Postgres / pgserver)
-- ============================================================================

-- pg_trgm accelerates ILIKE '%…%' search on /companies.
-- Not every Postgres build ships it (e.g. minimal embedded builds), so we
-- create it defensively: if it is unavailable we fall back to a plain btree
-- index on lower(name) — slower for sub-string search but the app still works.
DO $$
BEGIN
    CREATE EXTENSION IF NOT EXISTS pg_trgm;
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'pg_trgm unavailable (%); falling back to btree(lower(name))', SQLERRM;
END $$;

DROP TABLE IF EXISTS companies CASCADE;

CREATE TABLE companies (
    id            TEXT        PRIMARY KEY,                 -- 'c_000001' …  stable business id
    name          TEXT        NOT NULL,
    category      TEXT        NOT NULL,
    city          TEXT        NOT NULL,
    address       TEXT        NOT NULL DEFAULT '',
    rating        NUMERIC(2,1),                            -- 0.0 … 5.0, NULL = no rating yet
    reviews_count INTEGER     NOT NULL DEFAULT 0 CHECK (reviews_count >= 0),
    site          TEXT,                                    -- normalized: lowercased, trailing slash stripped
    phone         TEXT,                                    -- kept as-is from source
    source        TEXT        NOT NULL DEFAULT 'json',     -- 'json' | 'csv'
    loaded_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Search & filter indexes (the /companies page uses name ILIKE + city =)
CREATE INDEX companies_city_idx        ON companies (city);
CREATE INDEX companies_category_idx    ON companies (category);
CREATE INDEX companies_rating_idx      ON companies (rating DESC NULLS LAST);
CREATE INDEX companies_reviews_idx     ON companies (reviews_count DESC);
CREATE INDEX companies_name_lower_idx  ON companies (lower(name));        -- always-available fallback

-- "доля компаний с сайтом" по категориям — partial index ускорит COUNT
CREATE INDEX companies_has_site_idx
    ON companies (category) WHERE site IS NOT NULL;

-- GIN trigram index only if pg_trgm loaded successfully.
DO $$
BEGIN
    EXECUTE 'CREATE INDEX companies_name_trgm_idx
             ON companies USING gin (name gin_trgm_ops)';
EXCEPTION WHEN OTHERS THEN
    RAISE NOTICE 'trigram GIN index skipped (%); using btree(lower(name))', SQLERRM;
END $$;