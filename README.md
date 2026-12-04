<div align="center">

<img src="docs/assets/banner.svg" alt="CrossPrice - daily price intelligence for Egyptian e-commerce" width="100%">

<br>

<img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12">
<img src="https://img.shields.io/badge/Apache_Spark-4.1.1-E25A1C?style=for-the-badge&logo=apachespark&logoColor=white" alt="Apache Spark 4.1.1">
<img src="https://img.shields.io/badge/Apache_Iceberg-1.11-4A90E2?style=for-the-badge" alt="Apache Iceberg 1.11">
<img src="https://img.shields.io/badge/Trino-450-DD00A1?style=for-the-badge&logo=trino&logoColor=white" alt="Trino 450">
<img src="https://img.shields.io/badge/MinIO-S3-C72E49?style=for-the-badge&logo=minio&logoColor=white" alt="MinIO">
<img src="https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker Compose">

<img src="https://img.shields.io/badge/Bronze-live-3fb950?style=flat-square" alt="Bronze live">
<img src="https://img.shields.io/badge/Silver-live-3fb950?style=flat-square" alt="Silver live">
<img src="https://img.shields.io/badge/Gold-live-3fb950?style=flat-square" alt="Gold live">
<img src="https://img.shields.io/badge/Airflow-live-3fb950?style=flat-square" alt="Airflow live">
<img src="https://img.shields.io/badge/tests-516_passing-3fb950?style=flat-square" alt="516 tests passing">

<br>

**[Overview](#-overview)** ·
**[Data flow](#-data-flow)** ·
**[Quick start](#-quick-start)** ·
**[Data model](#-data-model)** ·
**[Data quality](#-data-quality)** ·
**[Project structure](#-project-structure)** ·
**[Roadmap](#-roadmap)** ·
**[Team](#-team)**

</div>

---

## 📌 Overview

Phone and laptop prices in Egypt change every day and differ between stores. **CrossPrice** scrapes the same **phones and laptops** from **Amazon.eg** and **Noon** every morning (phones: Apple, Samsung, Xiaomi/Redmi/Poco, Oppo, Huawei, Honor, Realme, Vivo, Infinix; laptops: Lenovo, HP, Dell, ASUS, Acer, Apple, MSI and more), cleans and validates them, and keeps a full price history in a lakehouse, so the cheapest store for any model can be answered with one SQL query. A website, an assistant trained from scratch (Arabic, English, Franco) and a WhatsApp bot read the same Gold tables.

It is built **data-engineering first**: the website is only the last consumer. The core is a scheduled, layered pipeline (**Bronze → Silver → Gold**) where every run is reproducible, re-runnable and checked for quality.

<table>
<tr>
<td width="25%" align="center"><h3>874</h3><sub>raw rows in Bronze</sub></td>
<td width="25%" align="center"><h3>855</h3><sub>clean rows in Silver</sub></td>
<td width="25%" align="center"><h3>2.2%</h3><sub>quarantined, with reasons</sub></td>
<td width="25%" align="center"><h3>0</h3><sub>duplicates on re-run</sub></td>
</tr>
</table>
<p align="center"><sub>First full Silver run: 8 scrape days, 8 Oct → 18 Nov 2026.</sub></p>

**What makes it solid**

- **One set of cleaning rules.** `transform/cleaning.py` is plain, unit-tested Python, and Spark applies the same functions. The rules are never written twice.
- **Nothing is silently dropped.** Every rejected row lands in `quarantine` with *all* the reasons it failed, not just the first one.
- **Safe to re-run.** Re-processing a day replaces that day atomically (Iceberg snapshot). Running it twice never duplicates rows.
- **Quality gate.** If more than 20% of a run is rejected (for example, a store changed its page layout), `products` is not touched and the job exits with code 1 so the scheduler flags it.
- **Same stack on every machine.** One `docker compose up` gives MinIO, the Iceberg catalog, Trino and Spark with the right jars.

---

## 🔄 Data flow

<div align="center">
<img src="docs/assets/data-flow.svg" alt="CrossPrice data flow: sources to scrapers to Bronze to Spark to Silver, Gold, Trino and serving" width="100%">
</div>

| Layer | Where | Format | What happens | Status |
|---|---|---|---|---|
| 🌐 **Sources** | Amazon.eg, Noon | HTML | Search and listing pages per category | ✅ Live |
| 🤖 **Scrapers** | Your machine (Chrome) | Python dicts | Selenium + BeautifulSoup. Values stay raw. A run with fewer than `MIN_PRODUCTS_PER_RUN` products fails instead of uploading | ✅ Live |
| 🥉 **Bronze** | MinIO `bronze/<source>/<category>/dt=YYYY-MM-DD/` | JSON | One file per run, append-only, with run metadata | ✅ Live |
| ⚙️ **Spark** | `crossprice-spark` container | — | Parse titles, convert types, dedupe per day, validate, quality gate | ✅ Live |
| 🥈 **Silver** | MinIO `iceberg/silver/` | Iceberg (Parquet) | `products`, `quarantine`, `run_log` | ✅ Live |
| 🥇 **Gold** | MinIO `iceberg/gold/` | Iceberg (Parquet) | Star schema: `fact_price` + 4 dimensions, cross-store matching, 4 serving tables for the API | ✅ Live |
| 🔎 **Trino** | `trino` container | SQL | One query engine over every Iceberg table | ✅ Live |
| 🖥️ **Serving** | FastAPI + web app | JSON / HTML | Best price per phone, price history | 🚧 API live, web app on mock data |
| ⏰ **Airflow** | Scheduler | — | Runs everything daily at 07:30 Cairo time (Noon scraped at 07:00 on Windows) | ✅ Live |

---

## 🛠️ Tech stack

| Area | Technology | Why |
|---|---|---|
| Scraping | Python, Selenium (undetected-chromedriver), BeautifulSoup | Both stores render with JavaScript |
| Object storage | MinIO (S3 API) | Local S3. The same code works on AWS S3 |
| Table format | Apache Iceberg (REST catalog) | Atomic writes, day-level overwrite, snapshots, time travel |
| Processing | Apache Spark 4.1.1 (PySpark) | Scales from a laptop to a cluster without code changes |
| Query engine | Trino 450 | SQL on the lakehouse for analysis and for the API |
| Orchestration | Apache Airflow 3 | Daily schedule, retries, a failed run when a store is missing |
| Serving | FastAPI (API) + React / TypeScript / Vite (web app) | Thin read-only API over Trino; the web app only calls the API |
| Packaging | Docker Compose | One command, same versions on every machine |
| Testing | pytest, Vitest, Playwright, GitHub Actions | 450 Python + 12 DAG + 54 web + 5 end-to-end tests; CI on every push (`.github/workflows/ci.yml`) |

---

## 🚀 Quick start

> **Prerequisites:** [Docker Desktop](https://www.docker.com/), Python 3.12+, Google Chrome (for the scrapers) and Git.

**1. Clone and configure**

```bash
git clone https://github.com/<your-org>/cross-price.git
cd cross-price
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
```

Fill the empty values in `.env`, at least `MINIO_ROOT_USER` and `MINIO_ROOT_PASSWORD` (8+ characters). `.env` is git-ignored; never commit it.

**2. Start the stack**

```bash
docker compose up -d --build   # first run builds the Spark image (~5-10 min)
docker compose ps              # all 4 services "running"
```

| Service | URL |
|---|---|
| MinIO console | http://localhost:9001 |
| Iceberg REST catalog | http://localhost:8181/v1/config |
| Trino | http://localhost:8085 |
| Spark UI (while a job runs) | http://localhost:4040 |

**3. Bronze: scrape**

```bash
python -m pip install -r requirements.txt
python scripts/run_amazon_ingestion.py
python scripts/run_noon_ingestion.py
python scripts/check_minio.py
```

**4. Silver: run the Spark job**

```powershell
# Windows PowerShell
.\scripts\run_spark_job.ps1 spark_jobs/bronze_to_silver.py --date 2026-11-18
.\scripts\run_spark_job.ps1 spark_jobs/bronze_to_silver.py --all
```

```bash
# Linux / macOS / Git Bash
./scripts/run_spark_job.sh spark_jobs/bronze_to_silver.py --all
```

<details>
<summary><b>Job options</b></summary>

| Option | Meaning |
|---|---|
| `--date YYYY-MM-DD` | Process one day (default: today in Cairo) |
| `--all` | Process every day found in Bronze |
| `--category mobiles` | Category to process |
| `--dry-run` | Run every check and print the report, write nothing |
| `--max-quarantine-rate 0.2` | Quality gate, per store: share of broken listings (also `MAX_QUARANTINE_RATE` in `.env`) |
| `--max-no-price-rate 0.5` | Quality gate, per store: share of listings with no price (also `MAX_NO_PRICE_RATE`) |

</details>

**5. Query with SQL**

```bash
docker exec -it trino trino --catalog iceberg --schema silver
```

```sql
-- rows per day and store
SELECT dt, source, count(*) FROM products GROUP BY 1, 2 ORDER BY 1, 2;

-- cheapest store per model and storage today
SELECT model, storage, source, min(price) AS best_price
FROM products
WHERE dt = current_date AND condition = 'New'
GROUP BY 1, 2, 3
ORDER BY model, storage, best_price;

-- did last night's run pass?
SELECT run_id, status, valid_rows, quarantine_rate FROM run_log ORDER BY run_at DESC LIMIT 5;
```

**6. Tests**

```bash
python -m pytest tests -v                      # fast tests, no Spark needed
RUN_SPARK_TESTS=1 python -m pytest tests -v    # + Spark tests (pyspark + Java 17)
```

> [!WARNING]
> - **Bronze is append-only.** Never edit or delete files under `bronze/`.
> - **Never delete files under `iceberg/` from the MinIO console.** It breaks the table. Drop tables from Trino or Spark instead.
> - `docker compose down` keeps all data. `docker compose down -v` **deletes** MinIO data and the catalog.

---

## 🧱 Data model

### Bronze: raw, as scraped

`price-intelligence-lake/bronze/<source>/<category>/dt=YYYY-MM-DD/products_<UTC time>_<run id>.json`

`dt` is the Cairo calendar day of the run. Every file carries `record-count`, `run-id`, `source` and `category` as object metadata.

### Silver: Iceberg tables (`iceberg.silver.*` in Trino)

| Table | Content | Partitioned by | Write mode |
|---|---|---|---|
| `products` | Valid rows, one per product per store per day | `dt`, `source` | Replace processed days |
| `quarantine` | Rejected rows + `quarantine_reasons` | `dt` | Replace processed days |
| `run_log` | One row per run: counts, quarantine rate, status | — | Append |

<details>
<summary><b><code>products</code> columns (25)</b></summary>

| Group | Columns |
|---|---|
| Identity | `source`, `category`, `source_product_id` (ASIN / Noon SKU), `title`, `url`, `image_url` |
| Parsed from title | `brand`, `model`, `storage`, `storage_gb`, `color`, `sim_type`, `version`, `condition` |
| Facts | `price` (decimal 12,2), `currency`, `rating`, `stock_status` |
| Time | `scraped_at` (UTC timestamp), `dt` (date) |
| Quality | `quality_flags` (warnings kept on valid rows) |
| Lineage | `price_raw`, `availability_raw`, `scraped_at_raw`, `source_file` |

</details>

### Gold: star schema

`fact_price` (one row per listing per day) with `dim_product`, `dim_listing`, `dim_platform` and `dim_date`. Two listings are the **same product** when category + brand + model + storage + condition match (color is ignored); see `transform/product_matching.py`. The API reads only the four serving tables (`v_*`). Full column list: [`docs/data_contract.md`](docs/data_contract.md).

```powershell
.\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --all          # build / rebuild Gold
.\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py                # today only
.\scripts\run_spark_job.ps1 spark_jobs/matching_report.py               # which phones matched, which did not
```

Every run also rebuilds the 4 tables the API reads (`v_latest_prices`, `v_price_comparison`, `v_price_history`, `v_matched_products`) and 12 **insight tables** for the website's Insights page (store duel per day, price moves, generations, storage ladder, new vs. refurbished, price bands, color premium, sellers, stock, and a data monitor). They are tables, not Trino views, because our Iceberg REST catalog has no view support; see the data contract (section 2b for the insights).

```powershell
.\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --serving-only   # rebuild only the v_* tables
```

Gold runs 7 checks (row count = Silver, unique listing per day, no empty keys, known store, known date, valid price, every key exists in dim_product / dim_listing) before writing anything; one failure writes nothing and exits 1.

---

### API

Read-only JSON over the four Gold serving tables, through Trino. Endpoints and examples: [`docs/api_contract.md`](docs/api_contract.md).

```powershell
docker compose up -d --build api          # first time / after code changes
start http://localhost:8000/api/docs      # try every endpoint in the browser
```

`/api/health`, `/api/offers`, `/api/products`, `/api/products/{product_key}`, `/api/products/{product_key}/history?days=30`, `/api/comparison`, `/api/insights`, `/api/insights/pipeline`, `/api/ask?q=…`.

### Insights page

`/insights` on the website: three tabs drawn from the insight tables. **Market** (which store is cheaper each day, average gap, biggest price moves this week, price trend per generation, most volatile prices, stock), **Buying guide** (is more storage worth it, new vs. refurbished, what each generation costs, phones by budget, color premium, sellers vs. price gap), **Data monitor** (rows per day per store, quarantine reasons, recent Silver runs).

### Brands

`config/scrape_targets.py` lists the searches (Amazon) and brand pages (Noon). The Amazon filter keeps real phones of
the nine brands and drops cases, tablets, watches, memory cards and spare parts (`is_phone_title`); Amazon cards that
put the brand only in a small heading get it put back in front of the title. Silver reads the model with one rule per
brand (`transform/cleaning.py`: `Galaxy S25 Ultra`, `Redmi Note 15 Pro+`, `Oppo Reno 15 F`, `Honor X9d` ...), never
takes the RAM for the storage, and quarantines what it cannot read (tablets, keypad phones). Checked on 1,160 real
titles (probe 25 Nov 2026): 1,149 read, the 11 left are not phones.

### Assistant (Ask page)

Ask in Arabic, English or Franco (“أرخص آيفون 15 برو”, “amazon or noon for iphone 17”). A small model trained **from scratch** (NumPy) understands the question; every answer comes from the Gold serving tables. Details and accuracy: [`docs/assistant.md`](docs/assistant.md). Retrain: `python -m api.assistant.train` (the API Docker build trains it automatically).

### Daily pipeline (Airflow)

Every day, without anyone running anything (`dags/mobile_pipeline_dag.py`, UI: http://localhost:8088):

| Time (Cairo) | Where | Step |
| --- | --- | --- |
| 07:00 | Windows scheduled task | scrape Noon with real Chrome → Bronze (Noon refuses headless Chrome) |
| 07:30 | Airflow | scrape Amazon.eg → Bronze, wait for Noon's file (until ~09:30) |
| then | Airflow → Spark container | Bronze → Silver → Gold, then check the API |

If one store fails, the other still reaches Gold, but the run is marked **failed** (task `all_stores_ok`).

```powershell
docker compose up -d --build airflow          # first time ~10 min, then turn the DAG on in the UI
.\scripts\schedule_noon_scraper.ps1           # once: register the 07:00 Noon task (-Remove to delete)
.\scripts\schedule_startup.ps1               # once: start Docker + the project at every sign-in (-Remove to delete)
```

**PC off at 07:00?** Nothing is lost for that day: at sign-in the *CrossPrice startup* task starts Docker Desktop and
`docker compose up -d`, the Noon task runs (it waits up to 10 min for MinIO) and Airflow runs the missed 07:30 run
(`catchup=False`). Only a day the PC stays off completely has no prices. Log: `debug\startup.log`.

Rebuild a day without scraping: *Trigger DAG w/ config* → `{"date": "2026-11-19", "scrape": false}`.

## ✅ Data quality

Every row is checked against **all** rules. Errors send it to `quarantine`; warnings keep it in Silver and add a flag.

| Type | Rules |
|---|---|
| ❌ **Error → quarantine** | missing title · missing / invalid URL · invalid source · missing product id · missing price · price outside 1,000-500,000 EGP · currency not EGP · missing / future `scraped_at` · invalid rating · missing brand · missing model · **missing storage** |
| ⚠️ **Warning → kept** | missing color · missing rating · unknown stock status · title may contain scraping noise |
| 🚦 **Quality gate** | checked **per store**: broken listings (with a price) > `MAX_QUARANTINE_RATE` (20%), or listings with no price > `MAX_NO_PRICE_RATE` (50%) → that store's `products` untouched for those days. Run logged as `ok`, `partial` (one store blocked) or `failed_quality` (both blocked, exit code 1) |

> Storage is an error, not a warning: in phones it drives the price. This rule is what catches accessories listed as "iPhone 15 Plus" for 117 EGP.

---

## 📂 Project structure

```text
cross-price/
├── docker-compose.yml         # MinIO + Iceberg REST + Trino + Spark (one command)
├── docker/
│   ├── spark/Dockerfile       # Spark 4.1.1 + Iceberg + S3A jars baked in
│   └── trino/catalog/         # Trino -> Iceberg catalog config
├── .env.example               # every setting, no secrets
├── requirements.txt           # scrapers + tests (runs on your machine)
│
├── config/
│   └── scrape_targets.py      # what to scrape: one line per category / store
├── scrapers/                  # Amazon + Noon (Selenium, raw values)
├── ingestion/                 # MinIO client + upload to Bronze
├── transform/
│   ├── cleaning.py            # THE cleaning rules (pure Python, tested)
│   └── product_matching.py    # cross-store matching rule + product / listing keys
├── spark_jobs/
│   ├── bronze_to_silver.py    # the Silver job: read -> clean -> validate -> write
│   ├── bronze_reader.py
│   ├── silver_cleaning.py     # applies transform/cleaning.py in Spark
│   ├── silver_validation.py   # error + warning rules
│   ├── silver_writer.py       # Iceberg writes, run_log
│   ├── silver_to_gold.py      # the Gold job: keys -> dims + fact -> checks -> write
│   ├── gold_tables.py         # fact_price, dim_date, dim_platform builders
│   ├── gold_dims.py           # dim_product, dim_listing (MERGE INTO)
│   ├── gold_checks.py         # the 7 Gold checks
│   ├── gold_writer.py         # Gold writes (day replace, create-or-replace)
│   ├── gold_views.py          # the 4 serving tables the API reads
│   ├── matching_report.py     # matched / one-store / near-miss report
│   └── spark_session.py       # MinIO + Iceberg catalog config
├── scripts/
│   ├── run_amazon_ingestion.py
│   ├── run_noon_ingestion.py
│   ├── run_spark_job.ps1      # run a Spark job (Windows)
│   ├── run_spark_job.sh       # run a Spark job (Linux / macOS)
│   ├── run_tests_in_spark.ps1 # run the Spark tests inside the container
│   ├── create_gold_views.ps1  # Trino views, for a future catalog with view support
│   └── check_minio.py         # what is in the bucket
├── tests/                     # pytest (Spark tests opt-in: RUN_SPARK_TESTS=1)
├── warehouse/views/           # Trino definitions of the 4 serving tables
├── dags/                      # Airflow DAG: daily scrape -> Bronze -> Silver -> Gold
├── api/                       # FastAPI over the Gold serving tables (docs/api_contract.md)
├── frontend/                  # web app (planned)
└── docs/                      # diagrams, data contract
```

---

## 🗺️ Roadmap

Timeline: **27 Sep 2026 → 25 Nov 2026**, 10-day sprints.

- [x] **Sprint 1:** environment, repository, data contract, first scraping tests
- [x] **Sprint 2:** scrapers for Amazon + Noon, Bronze layer on MinIO
- [x] **Sprint 3:** Spark cleaning, validation, quarantine, Iceberg Silver, tests
- [x] **Sprint 4:** cross-store matching + Gold star schema
- [x] **Sprint 5:** FastAPI + web app + price history
- [x] **Sprint 6:** Airflow schedule, monitoring, final demo
- [x] **After the plan (Nov → Dec 2026):** laptops end to end (scrapers, Silver, `gold_laptops`, API `?category=laptops`, website), the assistant (NumPy networks trained from scratch) and the WhatsApp bot, Arabic site, trusted-price filter in Gold, CI

---

## 🤝 Contributing

- **Branches:** `main` (stable) · one branch per member / feature. Every change to `main` goes through a Pull Request with one review.
- **Commits:** the title is the version only, details go in the body.

  | Change | Bump | Example |
  |---|---|---|
  | Breaking / new layer | Major | `v2.0.0` |
  | New feature | Minor | `v2.3.0` |
  | Fix | Patch | `v2.2.1` |

- **Definition of done:** runs in Docker, tests pass, documented.

---

## 👥 Team

| Name | Role |
|---|---|
| **Ali Saad** | Team Leader |
| Ibrahim Alaa | Team Member |
| George Bassem | Team Member |
| Anas Mahmoud | Team Member |
| Ahmed Hani | Team Member |

<div align="center">
<br>
<sub>Built with ☕ in Egypt · questions → <b>Ali Saad</b> or any team member</sub>
</div>
