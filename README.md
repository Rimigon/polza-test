# Polza — тестовое «Технический специалист / вайбкодер»

Решение всех 4 задач. Stack: **PostgreSQL 16 + Python (psycopg2) + Next.js 14 (App Router, TypeScript)**.

```
polza-test/
├── data_pack/              # исходные данные (page_001..020.json + review.csv)
├── db/
│   ├── schema.sql          # схема таблицы companies (Task 1)
│   ├── load_companies.py   # лоадер JSON → Postgres, дедупликация, upsert (Task 1)
│   ├── load_reviews.py     # лоадер review.csv → таблица reviews + флаги аномалий (Task 3)
│   ├── queries.sql         # 3 аналитических запроса (Task 1)
│   └── requirements.txt
├── web/                    # Next.js App Router (Task 2)
│   ├── app/companies/page.tsx   # Server Component, поиск + фильтр по городу
│   ├── app/api/cities/route.ts  # Route Handler (JSON)
│   ├── lib/db.ts            # пул pg + серверные запросы (параметризованный SQL)
│   ├── .env.example
│   ├── PROOF.md             # доказательство работы + «как проверял»
│   └── screenshots/         # 5 скриншотов
├── ANOMALIES.md            # Task 3 — все аномалии review.csv
├── TASK3_REPORT.md         # Task 3 — короткий отчёт по данным
├── TASK4_ANSWERS.md        # Task 4 — ответы про LLM-стек (без ИИ)
├── docker-compose.yml      # Postgres 16 одной командой
├── .env.example
└── README.md
```

## Быстрый старт

### 1. Поднять Postgres

```bash
docker compose up -d                                   # Postgres 16 на :5432
# или: бесплатный Supabase — взять DATABASE_URL из админки Supabase
export DATABASE_URL=postgresql://polza:polza@localhost:5432/polza
```

### 2. Task 1 — загрузка + запросы

```bash
pip install -r db/requirements.txt                     # psycopg2-binary
python db/load_companies.py --data data_pack           # 994 компании, дедупликация, upsert
psql "$DATABASE_URL" -f db/queries.sql                 # 3 запроса
# (для Supabase без psql: открой SQL Editor в дашборде и вставь содержимое db/queries.sql)
```

Ожидаемый вывод лоадера:
```
[load] parsed 994 unique companies from JSON (6 exact-duplicate ids skipped)
[load] inserted/upserted. companies=994  with_site=756  with_rating=915
```

### 3. Task 2 — веб-страница

```bash
cd web
cp .env.example .env.local        # вписать DATABASE_URL
npm install
npm run dev                       # http://localhost:3000/companies
```

Доказательство работы и скриншоты — в [`web/PROOF.md`](web/PROOF.md).

### 4. Task 3 — review.csv

```bash
python db/load_reviews.py --data data_pack
# печатает: 207 rows: 168 clean, 39 with anomalies + счётчики по видам
```

Полный перечень странностей — в [`ANOMALIES.md`](ANOMALIES.md), короткий отчёт — [`TASK3_REPORT.md`](TASK3_REPORT.md).

### 5. Task 4

Ответы про IDE/LLM-стек, подписки, сравнение моделей, тесты, разрешения агенту и CI —
в [`TASK4_ANSWERS.md`](TASK4_ANSWERS.md).

## Что я заметил и где застрял

- **Дедупликация.** В JSON 1000 записей, но 6 id дублированы точными копиями
  (`c_000224` и т.д.) → 994 уникальных. Лоадер делает `INSERT … ON CONFLICT (id) DO UPDATE`,
  поэтому повторный прогон тоже безопасен.
- **pg_trgm.** GIN-индекс для `ILIKE` требует расширения `pg_trgm`. В бандле pgserver
  его нет, поэтому в `schema.sql` создание индекса обёрнуто в `DO $$ … EXCEPTION`,
  и при отсутствии расширения берётся fallback `btree(lower(name))`. На Supabase/обычном
  Postgres trigram-индекс создастся.
- **Главный баг Task 2.** `node-postgres` возвращает `NUMERIC` строкой, поэтому
  `/companies` падал с `TypeError: rating.toFixed is not a function`, **но только когда
  в выдаче были строки** — на пустом поиске ошибки не было. Починил коэрсионом
  `Number(rating)` в `lib/db.ts`. Подробно в `web/PROOF.md`.
- **Главная аномалия Task 3.** `review.csv` назван «выгрузка для той же базы», но из
  207 id с базой Task 1 пересекаются только 6. Остальные — `c_001xxx` (за пределами
  базы) и `c_900xxx` (чужой префикс). Поэтому CSV не сливается в `companies`,
  а лежит в отдельной таблице `reviews` с флагами аномалий.