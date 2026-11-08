# CrossPrice Data Lakehouse

A local, end-to-end data lakehouse that tracks **iPhone prices on [Amazon.eg](https://www.amazon.eg)**.

A Python scraper writes raw JSON Lines to MinIO. Apache Spark processes that data through a medallion architecture (bronze → silver → gold) into Apache Iceberg tables stored in MinIO, with an Iceberg REST catalog holding table metadata. Trino queries the tables, and a small FastAPI service exposes the gold layer over HTTP.

Everything is designed to run on **one laptop**: the infrastructure lives in Docker Compose, the scraper and API run in a local Python environment, and Spark runs as one-shot Docker containers.

---

## Table of contents

- [Quick start](#quick-start)
- [Architecture](#architecture)
- [Why each component exists](#why-each-component-exists)
- [Services and ports](#services-and-ports)
- [Repository layout](#repository-layout)
- [Prerequisites](#prerequisites)
- [Setup](#setup)
- [Running the pipeline](#running-the-pipeline)
- [Using the scraper](#using-the-scraper)
- [Using Spark](#using-spark)
- [Using Trino](#using-trino)
- [Using Iceberg](#using-iceberg)
- [Using the API](#using-the-api)
- [Data contracts](#data-contracts)
- [Day-to-day operations](#day-to-day-operations)
- [Configuration reference](#configuration-reference)
- [Command reference](#command-reference)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [Design notes: what was deliberately left out](#design-notes-what-was-deliberately-left-out)
- [Known limitations](#known-limitations)
- [Glossary](#glossary)

---

## Quick start

```powershell
# 1. Credentials (password must be >= 8 chars, user >= 3)
Copy-Item .env.example .env
notepad .env

# 2. Local Python env (scraper + API only — Spark is in Docker)
uv sync

# 3. Infrastructure
docker compose up -d
docker compose ps                     # minio/rest/trino Up, minio-init Exited (0)

# 4. Verify the scraper without writing anything
uv run python -m scrapers.run amazon_scraper --max-pages 1 --dry-run

# 5. Scrape + run the whole Spark pipeline (builds the image on first use)
.\run_pipeline.ps1

# 6. Query over HTTP
uv run uvicorn api.app.main:app --reload --port 8000
```

That produces: raw JSONL + manifests in MinIO, three Iceberg schemas with seven tables, and an API over `gold.products_current`, `gold.price_changes`, and `gold.price_daily`.

---

## Architecture

```
                    ┌──────────────────────────────┐
                    │  scrapers/ (local Python/uv) │
                    │  amazon.eg iPhone search     │
                    └──────────────┬───────────────┘
                                   │ JSONL + run manifests
                                   ▼
                    ┌──────────────────────────────┐
                    │  MinIO (S3-compatible)       │
                    │  raw/ and warehouse/ buckets │
                    └───────┬──────────────┬───────┘
                            │              │
              ┌─────────────▼───┐   ┌──────▼─────────────────┐
              │ Iceberg REST    │   │ Spark (local[*])       │
              │ catalog :8181   │◄──┤ bronze/silver/gold jobs│
              │ SQLite metadata │   │ Iceberg runtime 1.6.0  │
              └─────────────┬───┘   └──────┬─────────────────┘
                            │              │
                            └──────┬───────┘
                                   ▼
                         ┌───────────────────┐
                         │ Trino :8080       │
                         │ iceberg catalog   │
                         │ reads S3 directly │
                         └─────────┬─────────┘
                                   │
                         ┌─────────▼─────────┐
                         │ FastAPI (local)   │
                         │ api.app.main:app  │
                         └───────────────────┘
```

### What happens during one pipeline run

1. `scrapers.run` imports a source module, generates a `run_id`, and collects product dicts.
2. If the scrape is trustworthy, it writes one JSONL object to `s3://raw/{source}/{dataset}/dt=…/run_{id}.jsonl`, **then** writes the manifest to `s3://raw/_runs/{source}/{dataset}/run_{id}.json`.
3. `create_tables.py` makes the namespaces and tables if they don't exist (idempotent).
4. `bronze_load.py` lists `_runs/`, ignores `failed` manifests and already-loaded `run_id`s, and appends every JSON line as an opaque `payload` string with lineage.
5. `silver_observations.py` parses `payload` into typed columns, `MERGE`s good rows into `silver.observations`, quarantines bad ones in `silver.rejected_records`, and records the run in `silver.processed_runs`.
6. `gold.py` rebuilds the three gold tables from silver with `CREATE OR REPLACE`.
7. Trino reads the tables; the API turns requests into Trino SQL.

Nothing runs on a schedule. Every stage is triggered by you and is safe to re-run.

---

## Why each component exists

The project is held together by five constraints: **local**, **replayable**, **restartable**, **engine-interoperable**, and **single-writer**. Every component below exists because of one of them.

### Runtime and libraries (host)

| Component | Why it exists | What breaks without it |
|---|---|---|
| **Python 3.14 + uv** | Smallest viable footprint for the two host processes (scraper, API). uv pins an exact interpreter (`.python-version`) and locks transitive deps (`uv.lock`), so a fresh clone resolves the same environment. | Ad-hoc virtualenvs with drifting versions; the codebase uses 3.14-only syntax (e.g. unparenthesized `except A, B:`), so it will not run on 3.13. |
| **requests** | One HTTP session for Amazon with controlled headers, timeouts, and retries for connection errors only. Retrying a CAPTCHA would make the block worse, hence the split. | Every fetch would be a fresh connection with no UA/locale headers; Amazon serves different markup. |
| **BeautifulSoup4** | Tolerant HTML parsing. Scrapers must survive attribute reordering and stray whitespace without a full browser. | Regex-parsing HTML; brittle beyond the first markup change. |
| **boto3** | S3 client for both directions of the raw layer: the scraper writes JSONL/manifests; `bronze_load.py` lists and reads them. | The scraper would need `mc`, and bronze would need Spark just to read manifests. |
| **python-dotenv** | Lets the host processes read the same `.env` that Compose consumes, so credentials are defined once. | Credentials would be duplicated in the shell and in Compose. |
| **pytest** | Fast unit tests for the parts that decide correctness: number/rating/title parsing and page-level failure detection. | Silent parser regressions masquerade as "no iPhones today". |
| **ruff** | Lint and format in one tool, no plugin matrix. | Style drift and dead imports; no CI gate. |

### Storage and table format

| Component | Why it exists | What breaks without it |
|---|---|---|
| **MinIO** | S3-compatible object store that runs locally. It plays the role of the cloud data lake bucket without an AWS account. Two buckets separate concerns: `raw/` (human-inspectable scraper output) and `warehouse/` (Iceberg data + metadata). | Nothing to point Spark/Iceberg at; you'd be back to a local filesystem, losing the S3 layout the project is meant to demonstrate. |
| **`minio-init`** | One-shot container that creates `raw/` and `warehouse/` after MinIO reports healthy. | The catalog and Spark would race an empty bucket list on first start. |
| **Apache Iceberg** | The table format: snapshots, manifests, ACID `MERGE`, schema evolution, hidden partitioning (`days(...)`), and time travel. It is what makes "rebuild gold" and "idempotent silver" safe and lets two engines share one dataset. | Plain Parquet directories: no atomic commits, no safe concurrent readers, no `MERGE`, no snapshot history, no cross-engine table semantics. |
| **Iceberg REST catalog** | A tiny HTTP service that maps `gold.price_changes` → the current metadata JSON in S3. Stateless from the client's point of view; Spark and Trino never talk to each other. | Every engine would need a shared Hive Metastore or manual metadata paths; Spark and Trino would disagree about what tables exist. |
| **SQLite catalog store** | The catalog's own persistence (a file in the `catalog-data` volume). Zero extra services, good enough for one node. | You'd need Postgres just to remember table names. This is also the part that makes the setup single-node-only (see limitations). |

### Compute

| Component | Why it exists | What breaks without it |
|---|---|---|
| **Apache Spark 3.5.3 (`local[*]`)** | The batch engine: JSON parsing, `MERGE INTO`, window functions (`ROW_NUMBER`, `LAG`), and `CREATE OR REPLACE`. Spark is the **only writer** of Iceberg tables, so all write semantics live in one place. | You'd have to hand-roll merges and window logic, or write from Trino and lose the medallion contract. |
| **Iceberg Spark runtime 1.6.0 + AWS bundle** | Jars baked into the image at build time. Iceberg's runtime is version-locked to the Spark minor (3.5 / Scala 2.12); the AWS bundle provides `S3FileIO`. | `ClassNotFoundException` for the catalog, or S3 access failures. This pinning is also why Spark is **Docker-only** (see design notes). |
| **`boto3` inside the image** | `bronze_load.py` needs to list manifests and fetch raw objects before Spark sees them. | Bronze ingestion would have to rely on Spark's S3A client just to discover runs. |
| **Docker (not local pyspark)** | Guarantees the exact Spark/Scala/Iceberg combination, avoids Windows Spark issues (`winutils`, native IO), and keeps a ~455 MB dependency out of the host environment. | Local Spark drifts from the image's jars; the code would fail in production-like runs but pass locally. |

### Query and serving

| Component | Why it exists | What breaks without it |
|---|---|---|
| **Trino 455** | A separate read engine with ANSI SQL over the same Iceberg tables. Ad-hoc questions don't require launching a Spark job, and the API gets a low-latency SQL endpoint. | Every query would be a batch job; the API would embed Spark. |
| **Trino native S3 file system** | Trino reads data files directly from MinIO using its own S3 client (`fs.native-s3`), not Spark's. | Queries would fail or fall back to slow paths. |
| **`trino` Python client** | The API's DB-API driver: one connection per request, parameterized queries, dict rows. | The API would have to speak Trino's HTTP protocol or shell out to the CLI. |
| **FastAPI** | Typed query parameters (`Query(50, ge=1, le=200)`), automatic OpenAPI docs at `/docs`, and a router per resource. | Hand-written HTTP plumbing and no schema for consumers. |
| **Uvicorn** | ASGI server with `--reload` for local development. | No way to serve the ASGI app. |
| **Docker Compose** | Declares the topology and, crucially, the **network names**: `minio:9000` and `rest:8181` inside the network versus `localhost:*` from the host. Also fans `MINIO_ROOT_*` out to `AWS_*` consumers. | A pile of `docker run` flags that drift from documentation. |
| **`run_pipeline.ps1`** | The DAG: ordered steps with exit-code gating. | Copy-pasting five commands and missing one. |
| **`tools` profile + `spark-pipeline`** | Keeps `docker compose up -d` a pure infrastructure command, while still allowing the whole batch to run in one container with a single command and `set -e` semantics. | Either Spark builds on every `up`, or the batch is four commands with no failure short-circuit. |

### Design decisions, and the problem they solve

- **Medallion (bronze/silver/gold)** — each layer is rebuildable from the one below. A parser bug is fixed by re-running silver; a transform bug by re-running gold. No re-scraping, no lost history.
- **Manifest written last** — the data object exists before the manifest that references it. A crashed scrape leaves an orphaned object but no manifest, so bronze never sees half a run. The inverse ordering would make partial data look valid.
- **Failed runs are excluded, not partial** — a CAPTCHA or layout change marks the run `failed` and exits non-zero. Stale prices can't be silently mistaken for fresh ones.
- **`silver.processed_runs`** — without it, a run whose records were *all* rejected would never be marked done, and its rejects would be appended on every pipeline execution.
- **`silver.rejected_records`** — quarantine keeps bad payloads inspectable instead of silently dropping them.
- **Gold is fully recomputed** — at this scale, `CREATE OR REPLACE … AS SELECT` is cheaper than incremental gold merge logic and is always internally consistent. The tradeoff is O(all silver) work per run.
- **Iceberg instead of Delta/Hudi/plain Parquet** — the REST catalog makes Spark-writes/Trino-reads work with no shared metastore, and the format has first-class support in both engines.
- **Two catalog names (`ice`, `iceberg`)** — cosmetic: each engine names its own catalog. Both resolve to the same REST service and warehouse.
- **Spark as one-shot containers** — `local[*]` has no daemon; a "running" Spark container would just be an idle shell. `docker compose run --rm` gives one JVM per job with no residue.
- **Read-only `./spark` mount** — prevents containers from writing `__pycache__` and other artifacts back into the repository.
- **API outside Compose** — reload-driven development is simpler, and the API is stateless. It costs one manual port and is listed as a limitation.

---

## Services and ports

| Service | Image | Port | Profile | Purpose |
|---|---|---|---|---|
| `minio` | `madlabcg/minio:madlab-2026.10` | `9000` S3, `9001` console | default | Object storage |
| `minio-init` | `madlabcg/minio:madlab-2026.10` | — | default | Creates `raw` and `warehouse`, then exits |
| `rest` | `tabulario/iceberg-rest:1.6.0` | `8181` | default | Iceberg REST catalog (SQLite metadata) |
| `trino` | `trinodb/trino:455` | `8080` | default | SQL query engine |
| `spark` | `crossprice-spark` (built from `spark/Dockerfile`) | — | `tools` | One Spark job |
| `spark-pipeline` | `crossprice-spark` | — | `tools` | All four jobs in one container |

Notes:

- The official MinIO images are no longer publicly pullable, so this project uses the `madlabcg/minio` build, which bundles both the server and the `mc` client. Both MinIO services use the same pinned image so the healthcheck and bucket-init commands stay consistent.
- Both Spark services are one-shot and share one image. `docker compose up -d` never starts or builds them.
- Volumes: `minio-data` and `catalog-data` (real names are prefixed with the Compose project: `crossprice_minio-data`, `crossprice_catalog-data`). The first holds every object; the second holds the catalog's SQLite file. `docker compose down -v` deletes both — that is the full reset.

### Endpoints

- MinIO console: <http://localhost:9001>
- Iceberg REST catalog: <http://localhost:8181>
- Trino UI: <http://localhost:8080/ui>
- API (when running): <http://localhost:8000/docs>

---

## Repository layout

```
.
├── docker-compose.yml         # MinIO, REST catalog, Trino, Spark tools
├── run_pipeline.ps1           # One-command scrape + Spark pipeline
├── pyproject.toml / uv.lock   # Python 3.14 environment
├── .env.example               # Required environment variables
├── scrapers/
│   ├── run.py                 # CLI runner: scrape → S3 manifest/data
│   ├── errors.py              # ScrapeIncomplete
│   └── sources/
│       └── amazon_scraper.py  # Amazon.eg iPhone parser
├── spark/
│   ├── Dockerfile             # Spark 3.5.3 + Iceberg 1.6.0 + boto3
│   ├── session.py             # Shared Spark/Iceberg session
│   └── jobs/
│       ├── create_tables.py   # Namespaces + tables
│       ├── bronze_load.py     # Raw manifests → bronze
│       ├── silver_observations.py
│       └── gold.py
├── trino/
│   └── iceberg.properties     # Trino Iceberg catalog config
├── api/
│   └── app/
│       ├── main.py            # FastAPI app, CORS, router wiring
│       ├── db.py              # Trino DB-API helper
│       └── routers/
│           └── products.py    # /products, /products/{id}/history, /changes
└── tests/
    └── test_amazon_scraper.py # Parser and page-failure tests
```

---

## Prerequisites

- **Docker Desktop** with Docker Compose v2. The project uses the top-level `name:` key, so containers are labelled `crossprice-*`.
- **Python 3.14** and [uv](https://docs.astral.sh/uv/); `.python-version` pins `3.14`.
- **PowerShell** for `run_pipeline.ps1` (Windows). Every command in this README also works individually on macOS/Linux.
- **Internet** for the first run: Docker images, Maven Central (Iceberg jars), PyPI (`boto3` in the Spark image), and Amazon.
- **Free ports**: `8080`, `8181`, `9000`, `9001`, and `8000` for the API.

---

## Setup

### 1. Configure environment variables

```powershell
Copy-Item .env.example .env
```

Edit `.env`:

```dotenv
MINIO_ROOT_USER=admin
MINIO_ROOT_PASSWORD=change-me-please
```

> **Important:** `MINIO_ROOT_PASSWORD` must be at least 8 characters and `MINIO_ROOT_USER` at least 3, or MinIO exits with `Invalid credentials`. `.env` is gitignored; `.env.example` is the template.

### 2. Install Python dependencies

```powershell
uv sync
```

This installs the scraper and API dependencies only. Spark is **not** a host dependency.

### 3. Start the infrastructure

```powershell
docker compose up -d
docker compose ps
```

This starts MinIO, waits for its healthcheck, runs `minio-init` to create the buckets, then starts the REST catalog and Trino. `minio-init` showing `Exited (0)` is success.

### 4. Scrape data

```powershell
# Safe smoke test: one page, print three records, write nothing
uv run python -m scrapers.run amazon_scraper --max-pages 1 --dry-run

# Real run: JSONL under raw/, manifest under _runs/
uv run python -m scrapers.run amazon_scraper
```

Use the `-m` form. `python scrapers/run.py` fails with `ModuleNotFoundError: No module named 'scrapers'` because script mode puts `scrapers/` (not the repo root) on `sys.path`.

### 5. Build the Spark image

```powershell
docker compose --profile tools build spark
```

The first build downloads the Spark base image plus the Iceberg runtime and AWS bundle from Maven Central. The image is tagged `crossprice-spark` and shared by both Spark services, so it is built once. `docker compose up` does **not** build it (both services are in the `tools` profile); `--build` on `docker compose run` builds when needed.

### 6. Run the Spark jobs

```powershell
# Whole batch in one container, stops at the first failure
docker compose --profile tools run --rm --build spark-pipeline
```

Or one job at a time while debugging:

```powershell
docker compose --profile tools run --rm spark spark/jobs/create_tables.py
docker compose --profile tools run --rm spark spark/jobs/bronze_load.py
docker compose --profile tools run --rm spark spark/jobs/silver_observations.py
docker compose --profile tools run --rm spark spark/jobs/gold.py
```

### 7. Run everything at once

```powershell
.\run_pipeline.ps1
```

The script starts the stack, scrapes, then runs `create_tables` → bronze → silver → gold in a single `spark-pipeline` container. Every step checks `$LASTEXITCODE` and stops on failure.

If PowerShell blocks the script:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_pipeline.ps1
```

---

## Running the pipeline

### Manual equivalent of the script

```powershell
docker compose up -d
uv run python -m scrapers.run amazon_scraper
docker compose --profile tools run --rm --build spark-pipeline
```

### What success looks like

| Check | Command | Expected |
|---|---|---|
| Stack | `docker compose ps` | `minio`, `rest`, `trino` Up; `minio-init` Exited (0) |
| Scrape | scraper output | `complete: N records` |
| Raw data | MinIO console → `raw` bucket | `amazon_eg/iphone/dt=…/run_*.jsonl` + `_runs/…/run_*.json` |
| Pipeline | `spark-pipeline` output | four `==> job` banners, exit 0 |
| Tables | `SHOW TABLES FROM iceberg.gold` | `products_current`, `price_changes`, `price_daily` |

### Incremental behaviour

Re-running is safe:

- **Bronze** compares manifests against `SELECT DISTINCT run_id` and skips anything already loaded.
- **Silver** skips runs present in `silver.processed_runs`.
- **Gold** is rebuilt from all of silver on every run.

A second pipeline run with no new scrape prints `No new runs.` and still recomputes gold. Scraping twice produces two manifests and two observation sets.

---

## Using the scraper

### Commands

```powershell
uv run python -m scrapers.run <source> [--max-pages N] [--dry-run]
uv run python -m scrapers.run amazon_scraper
uv run python -m scrapers.run amazon_scraper --max-pages 1 --dry-run
```

| Flag | Effect |
|---|---|
| `<source>` | Module name under `scrapers/sources/` (e.g. `amazon_scraper`) |
| `--max-pages N` | Stop after N result pages |
| `--dry-run` | Print the run status and three records; write nothing to S3 |

### Output and failure semantics

The runner owns storage, `run_id`, and timestamps; the source module only yields dicts.

- On success: data object first, manifest last, exit 0.
- On CAPTCHA, HTTP failure, unexpected layout, or **zero records**: manifest marked `failed`, exit 1, nothing written to the lakehouse.
- `--dry-run` also exits 1 for a failed scrape.
- Zero records is treated as failure on purpose: a soft block must not look like "all products delisted".

### Record shape

Each yielded dict needs at least `item_id`. The Amazon source emits:

```json
{
  "item_id": "B0XXXXXXXX",
  "title": "Apple iPhone 15 128GB Black",
  "price": 49999.0,
  "currency": "EGP",
  "availability": "In Stock",
  "rating": 4.5,
  "url": "https://www.amazon.eg/dp/B0XXXXXXXX",
  "image_url": "https://…"
}
```

The runner adds `source`, `run_id`, and `run_started_at`.

### Scraper behaviour

- Walks `https://www.amazon.eg/s?k=iPhone`, following `a.s-pagination-next`.
- Delays 2–2.5 s between pages; retries timeouts/connection errors up to 3 times; does **not** retry HTTP errors or CAPTCHAs.
- Deduplicates by `item_id` across pages; detects pagination loops.
- Rejects accessories using English and Arabic blocklists (`case`, `شاحن`, `جراب`, …) and requires a model token (`iPhone 15`, `iPhone SE`, `آيفون`).
- Uses only the live price, never the struck-through list price.
- Normalizes Arabic/Persian digits and both `1,234.56` and `1.234,56` decimal conventions.

### Adding a source

Create `scrapers/sources/<name>.py`:

```python
SOURCE = "noon_eg"
DATASET = "iphone"

def scrape(max_pages=None):
    # yield one dict per product; must include item_id
    ...
```

Then:

```powershell
uv run python -m scrapers.run noon_eg
```

No other changes are required: `source` is a column in every layer, and the API filters on it. Raise `ScrapeIncomplete` (from `scrapers.errors`) for anything that makes the run untrustworthy.

---

## Using Spark

Spark is **Docker-only**. There is no local `pyspark`, and `uv run python -m spark.jobs.…` will not work.

### Run a job

```powershell
docker compose --profile tools run --rm spark spark/jobs/gold.py
```

The service entrypoint is `spark-submit --master local[*]`, so arguments are `spark-submit` arguments, not Python's:

```powershell
docker compose --profile tools run --rm spark --conf spark.driver.memory=2g spark/jobs/gold.py
```

Job code is mounted from `./spark` **read-only**, so edit files on the host — no rebuild needed.

### Ad-hoc work: a scratch job

```python
# spark/jobs/scratch.py
from spark.session import get_spark

spark = get_spark("scratch")
spark.sql("SELECT * FROM ice.gold.products_current ORDER BY price DESC").show(20, truncate=False)
```

```powershell
docker compose --profile tools run --rm spark spark/jobs/scratch.py
```

### Interactive REPL

```powershell
docker compose --profile tools run --rm --no-deps --entrypoint /opt/spark/bin/pyspark spark
```

```python
spark.stop()                      # drop pyspark's default session; it has no Iceberg config
from spark.session import get_spark
spark = get_spark("repl")
spark.sql("SHOW TABLES IN ice.silver").show()
```

`spark.stop()` is required: `getOrCreate()` would otherwise return the plain session pyspark already started, without the catalog or extensions.

### Adding a job

1. Create `spark/jobs/<name>.py` using `get_spark("<name>")`.
2. Run it with `docker compose --profile tools run --rm spark spark/jobs/<name>.py`.
3. To include it in the batch, add its module name to the `for job in …` loop in `docker-compose.yml` (`spark-pipeline`).

### Adding or changing a table

Add `CREATE TABLE IF NOT EXISTS` to `spark/jobs/create_tables.py`, then run it. For an existing table, use `ALTER TABLE` (see [Using Iceberg](#using-iceberg)).

### Session configuration

`spark/session.py` builds the session from environment variables provided by Compose:

| Property | Value |
|---|---|
| `spark.sql.catalog.ice` | `org.apache.iceberg.spark.SparkCatalog` |
| `spark.sql.catalog.ice.type` | `rest` |
| `spark.sql.catalog.ice.uri` | `ICEBERG_REST_URI` (`http://rest:8181`) |
| `spark.sql.catalog.ice.warehouse` | `s3://warehouse/` |
| `spark.sql.catalog.ice.io-impl` | `S3FileIO` |
| `spark.sql.catalog.ice.s3.endpoint` | `S3_ENDPOINT` (`http://minio:9000`) |
| `spark.sql.catalog.ice.client.region` | `AWS_REGION` (`us-east-1`) |
| `spark.sql.session.timeZone` | `UTC` |

Credentials come from `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`, populated from the MinIO root credentials.

> The Spark UI (port 4040) runs inside the container and is not published. Use Trino/Spark SQL for inspection instead.

---

## Using Trino

### Interactive CLI

```powershell
docker compose exec trino trino
```

### Non-interactive

```powershell
docker compose exec -T trino trino --execute 'SHOW TABLES FROM iceberg.gold'
```

Windows strips bare double quotes when passing arguments to `docker.exe`. For Iceberg metadata tables, escape them:

```powershell
docker compose exec -T trino trino --execute 'SELECT * FROM iceberg.gold.\"products_current$snapshots\"'
```

Useful CLI flags: `--execute "<sql>"`, `--output-format CSV_HEADER|JSON|VERTICAL`, `--file <path>`, `--catalog`, `--schema`.

### External clients

- **DBeaver / JDBC**: Trino driver, `jdbc:trino://localhost:8080/iceberg`, any username, no password.
- **Python** (the `trino` package is already a dependency):

```python
from trino.dbapi import connect

conn = connect(host="localhost", port=8080, user="api", catalog="iceberg")
cur = conn.cursor()
cur.execute("SELECT item_id, title, price FROM gold.products_current ORDER BY price DESC LIMIT 5")
for row in cur.fetchall():
    print(row)
```

### Common queries

```sql
SHOW CATALOGS;
SHOW SCHEMAS FROM iceberg;
SHOW TABLES FROM iceberg.silver;
DESCRIBE iceberg.silver.observations;
SHOW CREATE TABLE iceberg.gold.products_current;

-- gold views
SELECT item_id, title, price, is_active
FROM iceberg.gold.products_current
ORDER BY price DESC;

SELECT * FROM iceberg.gold.price_changes ORDER BY scraped_at DESC LIMIT 20;
SELECT * FROM iceberg.gold.price_daily ORDER BY day DESC LIMIT 20;

-- operational visibility
SELECT count(*) FROM iceberg.bronze.scrape_records;
SELECT count(*) FROM iceberg.silver.observations;
SELECT count(*) FROM iceberg.silver.rejected_records;
SELECT * FROM iceberg.silver.processed_runs ORDER BY processed_at DESC;
```

### Role in this project

Trino is the **read** engine. Keep writes in Spark so the medallion and idempotency logic stays in one place. The API is just parameterized Trino SQL.

---

## Using Iceberg

Iceberg is not a service you call; it is the storage contract. You operate it through Spark (writes, DDL, maintenance) and Trino (reads).

Catalog names differ: `ice` in Spark, `iceberg` in Trino — same tables.

### Physical layout

```
warehouse/
└── gold/price_changes/
    ├── metadata/v1.metadata.json     # snapshots, schema, partition spec
    ├── metadata/*.avro               # manifest lists and manifests
    └── data/scraped_at_day=…/*.parquet
```

The REST catalog only remembers *which* metadata file is current. Deleting `catalog-data` without `minio-data` (or the reverse) is the classic way to break a setup here.

### Snapshots and time travel

```sql
-- Spark
SELECT * FROM ice.gold.products_current.snapshots;
SELECT * FROM ice.gold.products_current.history;
SELECT * FROM ice.gold.products_current VERSION AS OF 7803235095226374463;
SELECT * FROM ice.gold.products_current TIMESTAMP AS OF '2026-11-08 21:00:00';

-- Trino
SELECT * FROM iceberg.gold.price_changes FOR VERSION AS OF 7803235095226374463;
SELECT * FROM iceberg.gold.price_changes FOR TIMESTAMP AS OF TIMESTAMP '2026-11-08 21:00:00';
```

### Metadata tables

| What | Spark | Trino |
|---|---|---|
| Snapshots | `ice.gold.price_changes.snapshots` | `iceberg.gold."price_changes$snapshots"` |
| Data files | `.files` | `"price_changes$files"` |
| Manifests | `.manifests` | `"price_changes$manifests"` |
| Partitions | `.partitions` | `"price_changes$partitions"` |
| History | `.history` | `"price_changes$history"` |
| Refs | `.refs` | — |

### Schema evolution

Existing data is untouched; readers see the new schema.

```sql
ALTER TABLE ice.silver.observations ADD COLUMN seller string;
ALTER TABLE ice.silver.observations RENAME COLUMN rating TO stars;
ALTER TABLE ice.silver.observations ALTER COLUMN price TYPE decimal(14,2);
DESCRIBE ice.silver.observations;
```

If a column is added at the source, update the JSON schema in `silver_observations.py` too, or the new field stays inside `payload` only.

### Maintenance

```sql
ALTER TABLE ice.gold.price_changes EXECUTE expire_snapshots(retention_threshold => '7d');
ALTER TABLE ice.gold.price_changes EXECUTE rewrite_data_files;
ALTER TABLE ice.gold.price_changes EXECUTE rewrite_manifests;
```

At local scale this is optional; it matters once many small JSONL runs create many small Parquet files.

### Partitioning

- `bronze.scrape_records` and `silver.observations` use hidden `days(...)` partitioning.
- Gold tables are unpartitioned because they are rebuilt in full.

### Inspecting files without Spark

Use the MinIO console at <http://localhost:9001> (log in with `MINIO_ROOT_USER` / `MINIO_ROOT_PASSWORD`) and browse `warehouse/`. The `raw/` bucket is readable JSONL and JSON — the fastest way to see exactly what was scraped.

Optionally, the MinIO image bundles `mc`:

```powershell
docker compose run --rm --entrypoint /bin/sh minio -c 'mc alias set m http://minio:9000 "$MINIO_ROOT_USER" "$MINIO_ROOT_PASSWORD" && mc ls -r m/raw'
```

---

## Using the API

The API is a host process, not a Compose service. Trino must be up and gold populated.

```powershell
uv run uvicorn api.app.main:app --reload --port 8000
```

### Endpoints

| Endpoint | Parameters | Returns |
|---|---|---|
| `GET /products` | `q`, `source`, `include_inactive` (default false), `limit` (1–200, default 50), `offset` | Current products, one row per `(source, item_id)` |
| `GET /products/{item_id}/history` | `source` | All observations for an item, oldest first |
| `GET /changes` | `source`, `item_id`, `limit` (1–200, default 50) | Price movements, newest first |
| `GET /docs` | — | OpenAPI UI |

Examples:

```powershell
Invoke-RestMethod "http://localhost:8000/products?limit=5"
Invoke-RestMethod "http://localhost:8000/products?q=iphone%2015&include_inactive=true"
Invoke-RestMethod "http://localhost:8000/products/B0XXXXXXXX/history"
Invoke-RestMethod "http://localhost:8000/changes?limit=20"
```

Semantics:

- `/products` hides delisted items by default (`is_active = false` means "not seen in the latest scrape").
- `/products/{id}/history` reads `silver.observations`, not gold.
- `/changes` reads `gold.price_changes` (only rows where the price actually moved).

CORS allows `http://localhost:3000`; CORS methods are GET only.

### Adding an endpoint

Add a function to `api/app/routers/products.py` (or a new router module) that calls `api.app.db.query(...)` with `gold.*` or `silver.*` tables, then include the router in `api/app/main.py` if it is a new module.

### Connecting from a browser app

Run the frontend on `localhost:3000` (the CORS origin) and call `http://localhost:8000`. If you change the frontend origin, update the `allow_origins` list in `api/app/main.py`.

---

## Data contracts

### Raw layer (MinIO)

```
s3://raw/{source}/{dataset}/dt=YYYY-MM-DD/run_{run_id}.jsonl
s3://raw/_runs/{source}/{dataset}/run_{run_id}.json
```

Manifest schema:

```json
{
  "run_id": "hex",
  "status": "complete | failed",
  "item_count": 12,
  "source": "amazon_eg",
  "dataset": "iphone",
  "data_key": "amazon_eg/iphone/dt=2026-11-08/run_….jsonl",
  "started_at": "2026-11-08T21:53:41+00:00",
  "finished_at": "2026-11-08T21:53:57+00:00",
  "error": null
}
```

`data_key` is `null` for failed runs. A failed run may leave a data object behind only if the failure happened after the write — bronze still ignores it because the manifest says `failed`.

### Iceberg tables

| Layer | Table | Columns |
|---|---|---|
| Bronze | `bronze.scrape_records` | `source`, `dataset`, `run_id`, `run_started_at`, `source_file`, `ingested_at`, `payload` (raw JSON string) — partitioned by `days(run_started_at)` |
| Silver | `silver.observations` | `source`, `item_id`, `run_id`, `scraped_at`, `title`, `price decimal(12,2)`, `currency`, `availability`, `rating double`, `url`, `image_url` — partitioned by `days(scraped_at)` |
| Silver | `silver.rejected_records` | `run_id`, `payload`, `reason`, `rejected_at` |
| Silver | `silver.processed_runs` | `run_id`, `source`, `processed_at` |
| Gold | `gold.products_current` | `source`, `item_id`, `title`, `price`, `currency`, `availability`, `rating`, `url`, `image_url`, `last_seen_at`, `is_active` |
| Gold | `gold.price_changes` | `source`, `item_id`, `scraped_at`, `prev_price`, `price`, `change` |
| Gold | `gold.price_daily` | `source`, `item_id`, `day`, `min_price`, `max_price`, `avg_price` |

### Derived-column semantics

- **`products_current`**: newest observation per `(source, item_id)` via `ROW_NUMBER()`. `is_active` is true only when that observation's `scraped_at` equals the maximum `scraped_at` for the source — i.e. the item appeared in the latest scrape.
- **`price_changes`**: `LAG(price)` over observations with non-null price; emits only rows where `price <> prev_price`.
- **`price_daily`**: `MIN`/`MAX`/`AVG` per product per calendar day of `scraped_at`.
- **Silver dedupe**: `MERGE` keyed on `(source, item_id, run_id)`; duplicates within a run are dropped by key, not by time.

### Idempotency guarantees

| Job | Guard |
|---|---|
| `bronze_load` | Skips manifests with `status != complete` or `run_id` already in bronze |
| `silver_observations` | Skips runs in `processed_runs`; `MERGE` for good rows; dedupes rejects |
| `gold` | `CREATE OR REPLACE` — full rebuild, always consistent with silver |

---

## Day-to-day operations

### Refresh the data

```powershell
uv run python -m scrapers.run amazon_scraper
docker compose --profile tools run --rm --build spark-pipeline
```

### Inspect a specific run

1. Manifest: MinIO console → `raw/_runs/amazon_eg/iphone/run_<id>.json`
2. Raw rows: `raw/amazon_eg/iphone/dt=…/run_<id>.jsonl`
3. Bronze rows: `SELECT * FROM iceberg.bronze.scrape_records WHERE run_id = '<id>'`
4. Rejects: `SELECT * FROM iceberg.silver.rejected_records WHERE run_id = '<id>'`

### Stop and restart

```powershell
docker compose stop                    # keep containers and data
docker compose start
docker compose restart trino           # after a catalog race
docker compose down                    # remove containers, keep volumes
docker compose down -v                 # remove volumes — full reset
```

### Reset only the lakehouse tables

Drop and recreate via a scratch Spark job:

```python
from spark.session import get_spark
spark = get_spark("reset")
for t in ("ice.gold.price_daily", "ice.gold.price_changes", "ice.gold.products_current",
          "ice.silver.processed_runs", "ice.silver.rejected_records", "ice.silver.observations",
          "ice.bronze.scrape_records"):
    spark.sql(f"DROP TABLE IF EXISTS {t}")
```

The raw layer in MinIO is untouched, so the next pipeline run re-ingests every manifest because bronze is empty.

### Logs

```powershell
docker compose logs -f rest trino
docker compose logs --tail=100 minio
```

---

## Configuration reference

### Environment variables

| Variable | Consumed by | Notes |
|---|---|---|
| `MINIO_ROOT_USER` | MinIO, `minio-init`, REST, Trino, Spark containers, local scraper | At least 3 characters |
| `MINIO_ROOT_PASSWORD` | Same | At least 8 characters |
| `S3_ENDPOINT` | Spark (`session.py`, `bronze_load.py`) | `http://minio:9000` in Compose; the scraper defaults to `http://localhost:9000` |
| `ICEBERG_REST_URI` | Spark | `http://rest:8181` |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | REST, Spark, boto3 | Populated from the MinIO root credentials |
| `AWS_REGION` | REST, Spark | `us-east-1` |
| `CATALOG_WAREHOUSE`, `CATALOG_IO__IMPL`, `CATALOG_S3_ENDPOINT`, `CATALOG_S3_PATH__STYLE__ACCESS`, `CATALOG_URI` | REST catalog | Warehouse location, S3 FileIO, endpoint, path-style, SQLite URI |

`.env` holds only the two MinIO variables. Compose maps them to the `AWS_*` names each container needs.

### Compose vs host networking

| From | MinIO | REST catalog | Trino |
|---|---|---|---|
| Host / local scraper / API | `localhost:9000` | `localhost:8181` | `localhost:8080` |
| Inside Compose | `minio:9000` | `rest:8181` | `trino:8080` |

This is why the scraper defaults to `localhost:9000` while Spark gets `minio:9000`.

### Trino catalog

`trino/iceberg.properties` configures the `iceberg` catalog: REST type, warehouse `s3://warehouse/`, native S3 with path-style access against `minio:9000`, and credentials from `${ENV:MINIO_ROOT_USER}` / `${ENV:MINIO_ROOT_PASSWORD}`.

---

## Command reference

```powershell
# stack
docker compose up -d                                   # infra only
docker compose ps                                      # status
docker compose logs -f rest trino                      # logs
docker compose down                                    # stop, keep volumes
docker compose down -v                                 # stop, delete volumes
docker compose restart trino                           # catalog race fix

# scraper (host)
uv run python -m scrapers.run amazon_scraper
uv run python -m scrapers.run amazon_scraper --max-pages 1 --dry-run

# spark (docker, tools profile)
docker compose --profile tools build spark
docker compose --profile tools build --no-cache spark
docker compose --profile tools run --rm --build spark-pipeline
docker compose --profile tools run --rm spark spark/jobs/gold.py
docker compose --profile tools run --rm --no-deps --entrypoint /opt/spark/bin/pyspark spark

# trino
docker compose exec trino trino
docker compose exec -T trino trino --execute 'SHOW TABLES FROM iceberg.gold'

# api
uv run uvicorn api.app.main:app --reload --port 8000

# quality
uv run pytest -q
uv run ruff check .
uv run ruff format --check .
```

---

## Development

### Tests

```powershell
uv run pytest -q
uv run ruff check .
```

The suite covers `parse_number`, `parse_rating`, `is_iphone_title`, `parse_product`, and `parse_page`. `pyproject.toml` sets `pythonpath = ["."]`, so tests import the repo root without installation.

### Conventions worth keeping

- Do not write to Iceberg from Trino; keep writers in `spark/jobs/`.
- Keep source modules free of storage concerns: yield dicts, raise `ScrapeIncomplete`.
- Every job must be idempotent — assume it will be run twice.
- Gold tables are derived; never patch them by hand.
- New tables go in `create_tables.py` with `IF NOT EXISTS`.

---

## Troubleshooting

**`ModuleNotFoundError: No module named 'scrapers'`.** You ran `python scrapers/run.py`. Script mode puts `scrapers/` on `sys.path`, not the repo root. Use `uv run python -m scrapers.run amazon_scraper`.

**`ModuleNotFoundError: scrapers.sources.amazon_eg_iphone`.** Run the module by its actual filename: `amazon_scraper`.

**`service "spark" is not enabled`.** Both Spark services are in the `tools` profile. Add `--profile tools`.

**`No such image` / `crossprice-spark` missing.** Run with `--build`, or build once with `docker compose --profile tools build spark`.

**Spark jobs cannot write into `./spark`.** Intentional: the mount is read-only so containers don't leave `__pycache__` in the repo. Edit on the host.

**MinIO exits with `Invalid credentials`.** Root password under 8 characters or user under 3. Fix `.env`, `docker compose up -d`.

**MinIO image pull fails (`401 UNAUTHORIZED` / `pull access denied`).** Official images are gone; keep the pinned `madlabcg/minio` build or use another that bundles both server and `mc`.

**MinIO cannot write to the data volume after switching images.** The `madlabcg` image runs as UID `65532`; an older root-owned volume breaks it. Reset once with `docker compose down -v` (deletes lakehouse data).

**Spark build fails at the `ADD https://repo1.maven.org/...` steps.** Docker needs outbound access to Maven Central and PyPI. Configure Docker Desktop's proxy on corporate networks.

**Trino has no `iceberg` catalog, or `Trino server is still initializing`.** Trino waits only for the `rest` container to start, not to be ready. Wait for `SERVER STARTED` in `docker compose logs trino` (about 11 s), or `docker compose restart trino`.

**`mismatched input '$'` from the Trino CLI.** Windows stripped the quotes around a metadata table. Escape them: `'… iceberg.gold.\"products_current$snapshots\"'`.

**`Trino server is still initializing` mid-session.** The container restarted (Docker Desktop or a crash). Wait a few seconds and retry; metadata and data live in volumes.

**Spark jobs fail with a missing table.** Run `create_tables.py` first, then bronze → silver → gold.

**Pipeline prints `No new runs.`** Every complete manifest is already in bronze. That is correct; gold is still rebuilt.

**Scrape exits 1 with `CAPTCHA / robot-check page returned`.** Amazon blocked the run. It is recorded as `failed` and excluded. Retry later; nothing partial is ingested.

**`products_current` is empty but silver has rows.** Gold hasn't been rebuilt, or the silver rows have null `price` (gold filters those for price tables, but `products_current` includes them).

**Port already in use.** Change the host side of the mapping in `docker-compose.yml` (`8080`, `8181`, `9000`, `9001`), or stop the conflicting process.

**API returns 500 with a connection error.** Trino is down or still starting. The API connects to `localhost:8080`; check `docker compose ps trino` and the Trino UI.

---

## Design notes: what was deliberately left out

The repository history shows earlier iterations with Airflow DAGs, standalone ingestion scripts, a `transform/` package, a SQL Server loader, a `frontend/` folder, and a Noon scraper. The current architecture replaces them:

| Earlier approach | Replaced by | Why |
|---|---|---|
| Airflow DAGs / `dags/` | `run_pipeline.ps1` + one-shot Compose services | A scheduler on a laptop adds a service, a DB, and failure modes for a pipeline you trigger manually. |
| `ingestion/upload_to_minio.py` | `scrapers/run.py` | The runner owns storage, `run_id`, and manifests in one place, with failure semantics. |
| `transform/cleaning.py`, `validation.py` | Spark silver job | Same logic, but replayable from bronze and expressed as SQL/DataFrame operations. |
| `warehouse/loaders/load_to_sql_server.py` | Iceberg + Trino | No external database to install; snapshots and schema evolution come for free. |
| Static `frontend/` files | FastAPI + CORS for `localhost:3000` | The API is the contract; any frontend can consume it. |
| `scrapers/noon_scraper.py` | Only Amazon implemented | The runner is source-agnostic; add a module under `scrapers/sources/`. |
| Local `pyspark` dependency | Docker-only Spark | Iceberg's Spark runtime is version-locked to the Spark minor; local installs drift. |

Not implemented, by choice: scheduling, a second data source, authentication on the API, a containerized API, and multi-user concurrency.

---

## Known limitations

- **Single node.** Spark uses `local[*]`, the catalog uses a SQLite file, MinIO is one container. Development and experimentation only.
- **One writer.** Do not run Spark jobs concurrently against the same tables; `MERGE` and `CREATE OR REPLACE` are not coordinated across processes.
- **Full gold rebuild.** Every pipeline run recomputes gold from all of silver. Fine at thousands of rows, not at millions.
- **Bronze scans all manifests.** Each run lists `_runs/`; fine locally, would need a processed-manifest index at scale.
- **Single source.** Only Amazon.eg is implemented.
- **API outside Compose** and without authentication.
- **Scraper fragility.** Amazon can block with CAPTCHAs or change markup; failed runs are recorded and excluded rather than partially ingested.
- **Python 3.14 required.** `requires-python = ">=3.14"`, and the code uses 3.14-only syntax.
- **Silver dedupe is arbitrary on conflict.** If the same `item_id` appears twice in one scrape with different prices, `dropDuplicates` keeps an arbitrary row. Use a deterministic `row_number()` if that matters.
- **No retention policy.** Raw JSONL and snapshots accumulate until you add `expire_snapshots` or clean `raw/`.
- **Catalog/data coupling.** The SQLite catalog and the `warehouse` bucket must be reset together.

---

## Glossary

| Term | Meaning here |
|---|---|
| **Medallion** | Bronze (raw, faithful), silver (parsed, deduped), gold (derived, query-ready). |
| **Lakehouse** | Object storage + a table format that adds database semantics (ACID, schemas, snapshots). |
| **Iceberg snapshot** | An immutable commit of a table at a point in time; enables time travel. |
| **Manifest (Iceberg)** | A file listing the data files that make up a snapshot. |
| **Manifest (scrape)** | The JSON under `_runs/` that declares whether a scrape is trustworthy. |
| **REST catalog** | HTTP service mapping table names to the current Iceberg metadata file. |
| **Hidden partitioning** | Partitioning derived from a column (e.g. `days(scraped_at)`) without exposing a partition column to queries. |
| **Idempotent** | Safe to run repeatedly; the result does not depend on how many times it ran. |
| **`run_id`** | UUID identifying one scraper execution; the unit of lineage and dedupe across all layers. |
