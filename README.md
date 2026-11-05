# CrossPrice Data Lakehouse

A local, end-to-end data lakehouse for tracking iPhone prices on [Amazon.eg](https://www.amazon.eg).

A Python scraper writes raw JSON Lines to MinIO. Apache Spark then processes that raw data through a medallion architecture (bronze → silver → gold) using Apache Iceberg tables stored in MinIO, with an Iceberg REST catalog keeping the table metadata. Trino queries the resulting tables, and a small FastAPI service exposes the gold-layer data over HTTP.

The infrastructure runs locally with Docker Compose. The scraper and API run in the local Python environment, Spark jobs are launched through `docker compose run`, and Trino is queried with its bundled CLI.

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

### Services and ports

| Service | Image | Port | Purpose |
|---|---|---|---|
| `minio` | `madlabcg/minio:madlab-2026.10` | `9000` (S3), `9001` (console) | Object storage |
| `minio-init` | `madlabcg/minio:madlab-2026.10` | — | Creates the `raw` and `warehouse` buckets |
| `rest` | `tabulario/iceberg-rest:1.6.0` | `8181` | Iceberg REST catalog (SQLite metadata) |
| `trino` | `trinodb/trino:455` | `8080` | SQL query engine |
| `spark` | built from `spark/Dockerfile` | — | Batch jobs (`tools` profile, run on demand) |

The official MinIO images are no longer publicly pullable, so this project uses the `madlabcg/minio` build (it bundles both the `minio` server and the `mc` client). Both MinIO services use the same pinned image so the healthcheck and bucket-init commands stay consistent.

## Repository layout

```
.
├── docker-compose.yml         # MinIO, REST catalog, Trino, Spark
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
└── api/
    └── app/                   # FastAPI service over the gold layer
```

## Prerequisites

- **Docker Desktop** with Docker Compose v2 (the project uses the top-level `name:` key).
- **Python 3.14** and [uv](https://docs.astral.sh/uv/) — `.python-version` pins `3.14`.
- **PowerShell** for `run_pipeline.ps1` (Windows). On macOS/Linux, run the commands manually (see below).
- Internet access for the first build/pull: Docker images, Maven Central (Iceberg jars), and PyPI (`boto3`).
- Free local ports: `8080`, `8181`, `9000`, `9001`.

## Setup

### 1. Configure environment variables

```powershell
Copy-Item .env.example .env
```

Then edit `.env`:

```dotenv
MINIO_ROOT_USER=admin
MINIO_ROOT_PASSWORD=change-me-please
```

> **Important:** `MINIO_ROOT_PASSWORD` must be **at least 8 characters** and `MINIO_ROOT_USER` at least 3, or the MinIO container exits with `Invalid credentials`. `.env` is gitignored; `.env.example` is the template.

### 2. Install Python dependencies

```powershell
uv sync
```

### 3. Start the infrastructure

```powershell
docker compose up -d
docker compose ps
```

This starts MinIO, waits for it to become healthy, runs `minio-init` to create the `raw` and `warehouse` buckets, then starts the Iceberg REST catalog and Trino.

Check the services:

```powershell
docker compose ps
docker compose logs -f rest trino    # Ctrl+C to stop following
```

Endpoints:

- MinIO console: <http://localhost:9001>
- Iceberg REST catalog: <http://localhost:8181>
- Trino: <http://localhost:8080>

### 4. Scrape data

With MinIO running:

```powershell
# Safe smoke test: one page, print a few records, write nothing
uv run python -m scrapers.run amazon_scraper --max-pages 1 --dry-run

# Full run: writes JSONL under raw/ and a manifest under _runs/
uv run python -m scrapers.run amazon_scraper
```

The runner writes the data object first and the manifest last. A run that hits a CAPTCHA, HTTP failure, an unexpected page layout, or produces zero records is recorded as `failed`, exits non-zero, and is skipped by the bronze load. `--dry-run` also exits non-zero for a failed scrape.

### 5. Build the Spark image

```powershell
docker compose build spark
```

The first build downloads the Spark base image plus the Iceberg runtime and AWS bundle jars from Maven Central. Because the Compose project is named `CrossPrice`, the image is tagged `crossprice-spark`. Plain `docker compose up` does **not** build it because the service is behind the `tools` profile.

### 6. Run the Spark jobs

Run the jobs in order:

```powershell
docker compose run --rm spark spark/jobs/create_tables.py
docker compose run --rm spark spark/jobs/bronze_load.py
docker compose run --rm spark spark/jobs/silver_observations.py
docker compose run --rm spark spark/jobs/gold.py
```

`create_tables.py` is idempotent (`CREATE ... IF NOT EXISTS`) and creates the `bronze`, `silver`, and `gold` namespaces plus the tables. Spark and `pyspark` run inside the Docker image; they are not part of the local Python environment.

### 7. Run everything at once

```powershell
.\run_pipeline.ps1
```

The script does all of the above: starts the stack, scrapes, builds Spark, creates tables, and runs bronze → silver → gold. Every step checks its exit code and stops on failure.

If PowerShell blocks the script, run:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_pipeline.ps1
```

## Query the data

Open the Trino CLI:

```powershell
docker compose exec trino trino
```

Then:

```sql
SHOW CATALOGS;
SHOW SCHEMAS FROM iceberg;
SHOW TABLES FROM iceberg.gold;

SELECT * FROM iceberg.gold.products_current LIMIT 10;
SELECT * FROM iceberg.gold.price_changes ORDER BY scraped_at DESC LIMIT 20;
SELECT * FROM iceberg.gold.price_daily ORDER BY day DESC LIMIT 20;
```

The Trino catalog is named `iceberg`; the Spark catalog is named `ice`. Both point at the same REST catalog and warehouse.

## Run the API

The API is not part of Docker Compose. With Trino running and the gold tables populated:

```powershell
uv run uvicorn api.app.main:app --reload --port 8000
```

Endpoints:

- `GET /products?q=<search>&source=<source>&limit=50&offset=0` — current products (delisted items are hidden unless `include_inactive=true`)
- `GET /products/{item_id}/history?source=<source>` — price/availability history
- `GET /changes?source=<source>&item_id=<item_id>&limit=50` — recent price changes
- `GET /docs` — interactive OpenAPI docs

The API connects to Trino at `localhost:8080` with catalog `iceberg`, and its CORS config allows `http://localhost:3000`.

## Data layout and tables

Raw storage in MinIO:

```
s3://raw/{source}/{dataset}/dt=YYYY-MM-DD/run_{run_id}.jsonl
s3://raw/_runs/{source}/{dataset}/run_{run_id}.json
```

The manifest under `_runs/` is written last and records `status`, `item_count`, `data_key`, timestamps, and any error. Iceberg data files and metadata live under `s3://warehouse/`.

Iceberg tables:

| Layer | Table | Contents |
|---|---|---|
| Bronze | `ice.bronze.scrape_records` | Raw JSON payloads plus source/run/file lineage |
| Silver | `ice.silver.observations` | Parsed, deduplicated product observations |
| Silver | `ice.silver.rejected_records` | Payloads missing `item_id` or `title` |
| Silver | `ice.silver.processed_runs` | Run IDs already consumed by the silver job |
| Gold | `ice.gold.products_current` | Latest observation per `(source, item_id)` |
| Gold | `ice.gold.price_changes` | Price changes between consecutive observations |
| Gold | `ice.gold.price_daily` | Min/max/avg price per product per day |

## Configuration

| Variable | Used by | Notes |
|---|---|---|
| `MINIO_ROOT_USER` | MinIO, `minio-init`, REST, Trino, Spark, scraper | At least 3 characters |
| `MINIO_ROOT_PASSWORD` | MinIO, `minio-init`, REST, Trino, Spark, scraper | At least 8 characters |
| `S3_ENDPOINT` | Spark | Set to `http://minio:9000` in Compose; the local scraper defaults to `http://localhost:9000` |
| `ICEBERG_REST_URI` | Spark | `http://rest:8181` in Compose |
| `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | REST, Spark | Populated from the MinIO root credentials |
| `AWS_REGION` | REST, Spark | `us-east-1` |
| `CATALOG_*` | REST catalog | Warehouse, S3 file IO, endpoint, path-style access, SQLite URI |

Trino reads `trino/iceberg.properties`, which uses `${ENV:MINIO_ROOT_USER}` and `${ENV:MINIO_ROOT_PASSWORD}` to pick up the same credentials.

## Useful commands

```powershell
docker compose ps                     # Service status
docker compose logs -f                # All logs
docker compose up -d                  # Start infra
docker compose down                   # Stop containers, keep data
docker compose down -v                # Stop and delete MinIO + catalog data
docker compose build --no-cache spark # Rebuild Spark from scratch
docker image ls crossprice-spark      # Check the built image
docker compose run --rm spark --version
```

## Troubleshooting

**MinIO exits with `Invalid credentials`.** The root password is shorter than 8 characters (or the user is shorter than 3). Fix `.env` and re-run `docker compose up -d`.

**MinIO image pull fails (`401 UNAUTHORIZED` / `pull access denied`).** The official MinIO images are no longer publicly available. Keep the pinned `madlabcg/minio` image, or point both MinIO services at another maintained build that includes both the server and `mc`.

**MinIO cannot write to the data volume after switching images.** The `madlabcg` image runs as UID `65532`. A volume created by an older root-running image may be root-owned. Reset it once with `docker compose down -v` (this deletes the lakehouse data).

**`ModuleNotFoundError: scrapers.sources.amazon_eg_iphone`.** Run the scraper module by its actual filename: `amazon_scraper`.

**Spark build fails at the `ADD https://repo1.maven.org/...` steps.** Docker needs outbound access to Maven Central and PyPI. Configure Docker Desktop's proxy if you are behind a corporate network.

**Trino has no `iceberg` catalog / startup errors.** Check `docker compose logs rest trino`. Trino currently waits only for the REST container to start, not to become ready; if the first attempt races, restart Trino with `docker compose restart trino`.

**Spark jobs fail with a missing table.** Run `create_tables.py` first, then bronze → silver → gold in order. `run_pipeline.ps1` already does this.

**Port already in use.** Change the host side of the relevant mapping in `docker-compose.yml` (`8080`, `8181`, `9000`, `9001`).

## Known limitations

- Local, single-node setup: Spark uses `local[*]`, the catalog uses a SQLite file, and MinIO runs as a single container. This is for development and experimentation, not production.
- Only the Amazon.eg source is implemented; the runner is designed so additional sources can be added under `scrapers/sources/`.
- The API is run separately from Docker Compose.
- The scraper targets Amazon.eg and can be blocked by CAPTCHAs or markup changes. Failed runs are recorded and excluded from the lakehouse rather than partially ingested.
- Requires Python 3.14 (`pyproject.toml`: `requires-python = ">=3.14"`).
