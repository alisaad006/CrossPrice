# Live website: Supabase + Vercel

The pipeline stays on this PC. Once a day, the Gold tables the website needs are copied to Supabase (reverse
ETL); the API and the website run on Vercel and read that copy. Nothing on this PC is opened to the internet.

```
this PC   Scrapers → Bronze → Silver → Gold (Iceberg)   ← Airflow, 07:30 Cairo
                                          │  task publish_supabase (scripts/publish_supabase.py)
                                          ▼
online    Supabase Postgres: schemas gold, gold_laptops (read copy)
             ▲  crossprice_reader (SELECT only), transaction pooler
          API on Vercel (FastAPI, DATA_BACKEND=postgres) ← /api/*  ← website on Vercel (React)
                                                                   └─ AI assistant (/api/ask)
```

| Piece | Where | What it does |
|---|---|---|
| `scripts/publish_supabase.py` | runs in `crossprice-api` | Reads every table the API uses from Trino and writes them to Supabase in **one transaction** (the site never sees half a day). Refuses to publish an empty `v_latest_prices`. |
| Airflow task `publish_supabase` | after both Gold branches | Runs it every day; **skipped** while `SUPABASE_DB_URL` is not in `.env`. |
| `api/db.py` `postgres_query` | the live API | Same SQL as on Trino (`api/repository.py`); `to_postgres` only changes `?` placeholders and `date_add`. Read-only transaction, 20 s timeout. |
| `scripts/deploy_web.ps1` | by hand, when the code changes | Deploys the API (with the assistant's model) and the built React site to Vercel. Prices need no redeploy. |

## First time

1. **Supabase password and connection string.** Supabase > your project > **Connect** > **Session pooler**: copy the
   URI and put your database password in it. Add to `.env` (never commit it, never paste it in a chat):
   ```
   SUPABASE_DB_URL=postgresql://postgres.<project>:<password>@aws-0-<region>.pooler.supabase.com:5432/postgres
   SUPABASE_READER_PASSWORD=<a long random password you make up>
   ```
2. **Rebuild the API container** (it now has the Postgres client; trains the assistant once, ~15 min):
   `docker compose up -d --build api`
3. **First publish:** `.\scripts\publish_supabase.ps1`. Check in Supabase > Table Editor > schema `gold`.
4. **Deploy:** `.\scripts\deploy_web.ps1`. It prints the website address and checks site → API → Supabase.

From then on Airflow publishes every day after Gold; the website shows the new prices without a redeploy.

## Security

- The live API logs in as **`crossprice_reader`**, which can only `SELECT` the `gold` and `gold_laptops` schemas
  (and every query runs in a read-only transaction). The admin connection string stays in `.env` on this PC.
- `gold` / `gold_laptops` are not exposed through Supabase's REST API (only `public` is, by default), so the data is
  reachable only through our API, with its rate limit on `/api/ask`.
- Secrets are passed to Docker and Vercel by name or as deployment settings, never printed (the deploy log masks them).

## Limits (free plans)

- Supabase Free pauses a project after a week without database activity; the daily publish and site visits keep it awake.
  500 MB per project; the published tables are a few MB.
- Vercel Hobby is for personal, non-commercial projects. The API bundle (FastAPI + NumPy + model) is far below the
  Python function size limit.
- The prices are as fresh as the last publish: if this PC is off for a day, the site shows the last day it published
  (the date is on the site).
