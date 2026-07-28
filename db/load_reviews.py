#!/usr/bin/env python3
"""
Task 3 loader — loads data_pack/review.csv into a separate `reviews` table
and writes a short data report to stdout.

The CSV is deliberately *not* merged into `companies`: it is labelled a
"свежая выгрузка для той же базы" but the ids don't match (see ANOMALIES.md),
so we keep it isolated and report on it as-is.

Every row is preserved with its raw values alongside cleaned/typed columns,
so the anomalies are queryable rather than silently dropped.

Usage:
    DATABASE_URL=postgresql://... python load_reviews.py [--data data_pack]
"""

from __future__ import annotations
import argparse, csv, os, re, sys
from collections import Counter

try:
    import psycopg2
    from psycopg2.extras import execute_values
except ImportError:
    sys.exit("psycopg2-binary not installed:  pip install psycopg2-binary")


URL_LIKE = re.compile(r"^https?://", re.I)
PHONE_LIKE = re.compile(r"^\+7 \(\d{3}\) \d{3}-\d{2}-\d{2}$")
ID_LIKE = re.compile(r"^c_\d{6}$")

# Canonical city list — taken from the JSON source (Task 1 base).
# Any city not in this set is by definition not normalized.
CANONICAL_CITIES = {
    "Москва", "Санкт-Петербург", "Новосибирск", "Екатеринбург", "Краснодар",
    "Ростов-на-Дону", "Казань", "Челябинск", "Омск", "Воронеж", "Пермь",
    "Тюмень", "Уфа", "Сочи", "Самара", "Тула", "Ярославль", "Калуга",
    "Волгоград", "Нижний Новгород",
}


def is_empty(v) -> bool:
    return v is None or v.strip() in ("", "null", "NULL", "None", "N/A", "n/a", "NA", "-")


def looks_like_mojibake(s: str) -> bool:
    """True if `s` is UTF-8 bytes of Cyrillic decoded as CP1251.

    'РњРѕСЃРєРІР°' -> encode cp1251 -> decode utf-8 -> 'Москва'.
    """
    if not any(ord(c) > 127 for c in s):
        return False
    try:
        recovered = s.encode("cp1251").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return False
    return recovered != s and any(ord(c) > 127 for c in recovered)


def to_rating(v):
    if is_empty(v):
        return None
    try:
        return float(v.replace(",", "."))
    except (TypeError, ValueError):
        return None


def to_int(v):
    if is_empty(v):
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def classify(row) -> list[str]:
    """Return a list of anomaly flags for one CSV row."""
    f = []
    cid = (row.get("id") or "").strip()
    if not cid:
        f.append("empty_id")
    elif not ID_LIKE.match(cid):
        f.append("bad_id_format")
    if is_empty(row.get("name")):
        f.append("empty_name")
    elif looks_like_mojibake((row.get("name") or "").strip()):
        f.append("name_mojibake")
    if is_empty(row.get("category")):
        f.append("empty_category")
    # category that is actually a city name (column swap)
    if (row.get("category") or "").strip() in CANONICAL_CITIES:
        f.append("category_looks_like_city")

    city_raw = row.get("city") or ""
    city = city_raw.strip()
    if not city:
        f.append("empty_city")
    elif city.lower().startswith("ул.") or city.startswith("ул."):
        f.append("city_looks_like_address")
    elif city_raw != city:
        f.append("city_trailing_space")
    elif looks_like_mojibake(city):
        f.append("city_mojibake")
    elif city not in CANONICAL_CITIES:
        f.append("city_not_normalized")

    r = to_rating(row.get("rating"))
    if is_empty(row.get("rating")):
        f.append("rating_missing")
    elif r is None:
        f.append("rating_unparseable")
    elif r < 0 or r > 5:
        f.append("rating_out_of_range")

    rc = to_int(row.get("reviews_count"))
    if rc is None and not is_empty(row.get("reviews_count")):
        f.append("reviews_unparseable")
    elif rc is not None and rc < 0:
        f.append("reviews_negative")
    if r is not None and rc == 0:
        f.append("rating_but_zero_reviews")
    if is_empty(row.get("rating")) and rc is not None and rc > 0:
        f.append("no_rating_but_has_reviews")

    site = (row.get("site") or "").strip()
    if not is_empty(row.get("site")) and not URL_LIKE.match(site):
        f.append("site_not_url")
    phone = (row.get("phone") or "").strip()
    if not is_empty(row.get("phone")) and not PHONE_LIKE.match(phone):
        f.append("phone_bad_format")
    return f


SCHEMA = """
DROP TABLE IF EXISTS reviews CASCADE;
CREATE TABLE reviews (
    id                 TEXT,
    name               TEXT,
    category           TEXT,
    city               TEXT,
    address            TEXT,
    rating_raw         TEXT,
    rating             NUMERIC(3,1),
    reviews_count_raw  TEXT,
    reviews_count      INTEGER,
    site               TEXT,
    phone              TEXT,
    anomalies          TEXT[],
    loaded_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX reviews_anom_idx ON reviews USING gin (anomalies);
CREATE INDEX reviews_id_idx   ON reviews (id);
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.environ.get("DATA_DIR", "data_pack"))
    ap.add_argument("--dsn", default=os.environ.get("DATABASE_URL"))
    args = ap.parse_args()
    if not args.dsn:
        sys.exit("DATABASE_URL is required")

    path = os.path.join(args.data, "review.csv")
    rows = list(csv.DictReader(open(path, encoding="utf-8")))

    out = []
    for r in rows:
        flags = classify(r)
        out.append((
            (r.get("id") or "").strip() or None,
            None if is_empty(r.get("name")) else r["name"].strip(),
            None if is_empty(r.get("category")) else r["category"].strip(),
            None if is_empty(r.get("city")) else r["city"].strip(),
            None if is_empty(r.get("address")) else r["address"].strip(),
            (r.get("rating") or "").strip() or None,
            to_rating(r.get("rating")),
            (r.get("reviews_count") or "").strip() or None,
            to_int(r.get("reviews_count")),
            None if is_empty(r.get("site")) else r["site"].strip(),
            None if is_empty(r.get("phone")) else r["phone"].strip(),
            flags,
        ))

    conn = psycopg2.connect(args.dsn)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute(SCHEMA)
    execute_values(cur, """
        INSERT INTO reviews
            (id,name,category,city,address,rating_raw,rating,reviews_count_raw,
             reviews_count,site,phone,anomalies)
        VALUES %s
    """, out)

    total = len(out)
    clean = sum(1 for r in out if not r[11])
    dirty = total - clean
    print(f"[reviews] loaded {total} rows: {clean} clean, {dirty} with anomalies")
    kinds = Counter(a for r in out for a in r[11])
    print("[reviews] anomaly counts:")
    for k, n in kinds.most_common():
        print(f"    {n:>4}  {k}")
    conn.close()


if __name__ == "__main__":
    main()