#!/usr/bin/env python3
"""
Task 1 loader — reads data_pack/page_*.json and upserts all companies into Postgres.

Usage:
    DATABASE_URL=postgresql://postgres:postgres@localhost:5432/polza \
        python load_companies.py [--data data_pack] [--truncate]

Design notes:
  * Idempotent upsert (INSERT ... ON CONFLICT (id) DO UPDATE) — safe to re-run.
  * Deduplication: the source contains 6 exact duplicate ids (c_000224 etc.);
    upsert keeps the last seen row, so 1000 rows -> 994 unique companies.
  * rating/reviews_count coerced with type guards; bad values -> NULL / skip.
  * site is normalized (lowercased, trailing '/' removed) but NOT validated as URL.
"""

from __future__ import annotations
import argparse, glob, json, os, re, sys, time
from pathlib import Path
from urllib.parse import urlparse

try:
    import psycopg2
    from psycopg2.extras import execute_values
except ImportError:
    sys.exit("psycopg2-binary not installed:  pip install psycopg2-binary")


URL_LIKE = re.compile(r"^https?://", re.I)


def norm_site(s):
    if not s or not str(s).strip():
        return None
    s = str(s).strip()
    if not URL_LIKE.match(s):
        return s  # keep raw; flagged as anomaly only in Task 3
    return s.lower().rstrip("/")


def to_rating(v):
    if v is None or v == "":
        return None
    try:
        r = float(v)
    except (TypeError, ValueError):
        return None
    if 0 <= r <= 5:
        return round(r, 1)
    return None  # out-of-range ratings are dropped (Task 1 = clean load)


def to_int(v):
    if v is None or v == "":
        return 0
    try:
        i = int(v)
        return i if i >= 0 else None
    except (TypeError, ValueError):
        return None


def load_json(data_dir: str):
    rows, seen, dup_count = [], set(), 0
    files = sorted(glob.glob(os.path.join(data_dir, "page_*.json")))
    if not files:
        sys.exit(f"no page_*.json under {data_dir}")
    for f in files:
        page = json.load(open(f, encoding="utf-8"))
        for it in page.get("items", []):
            cid = (it.get("id") or "").strip()
            if not cid:
                continue
            if cid in seen:
                dup_count += 1
                continue
            seen.add(cid)
            rows.append((
                cid,
                (it.get("name") or "").strip() or None,
                (it.get("category") or "").strip() or None,
                (it.get("city") or "").strip() or None,
                (it.get("address") or "").strip(),
                to_rating(it.get("rating")),
                to_int(it.get("reviews_count")) or 0,
                norm_site(it.get("site")),
                (it.get("phone") or "").strip() or None,
                "json",
            ))
    return rows, dup_count


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.environ.get("DATA_DIR", "data_pack"))
    ap.add_argument("--dsn", default=os.environ.get("DATABASE_URL"))
    ap.add_argument("--schema", default=os.path.join(os.path.dirname(__file__), "schema.sql"))
    ap.add_argument("--truncate", action="store_true", help="DROP+recreate schema before load")
    args = ap.parse_args()
    if not args.dsn:
        sys.exit("DATABASE_URL is required (or pass --dsn)")

    t0 = time.time()
    rows, dup_count = load_json(args.data)
    print(f"[load] parsed {len(rows)} unique companies from JSON "
          f"({dup_count} exact-duplicate ids skipped)")

    conn = psycopg2.connect(args.dsn)
    conn.autocommit = True
    cur = conn.cursor()

    if args.truncate or True:
        cur.execute(open(args.schema, encoding="utf-8").read())

    execute_values(cur, """
        INSERT INTO companies
            (id,name,category,city,address,rating,reviews_count,site,phone,source)
        VALUES %s
        ON CONFLICT (id) DO UPDATE SET
            name = EXCLUDED.name,
            category = EXCLUDED.category,
            city = EXCLUDED.city,
            address = EXCLUDED.address,
            rating = EXCLUDED.rating,
            reviews_count = EXCLUDED.reviews_count,
            site = EXCLUDED.site,
            phone = EXCLUDED.phone,
            source = EXCLUDED.source,
            loaded_at = now()
    """, rows)

    cur.execute("SELECT count(*), count(site), count(rating) FROM companies")
    total, with_site, with_rating = cur.fetchone()
    print(f"[load] inserted/upserted. companies={total}  with_site={with_site}  with_rating={with_rating}")
    print(f"[load] done in {time.time()-t0:.2f}s")
    conn.close()


if __name__ == "__main__":
    main()