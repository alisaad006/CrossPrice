# Start MinIO, the Iceberg REST catalog, and Trino before scraping.
# This also runs minio-init, which creates the raw/warehouse buckets.
docker compose up -d
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

uv run python -m scrapers.run amazon_scraper
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Build the Spark image (cached after the first run).
docker compose build spark
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Idempotent: creates the bronze/silver/gold namespaces and tables if missing.
docker compose run --rm spark spark/jobs/create_tables.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

docker compose run --rm spark spark/jobs/bronze_load.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

docker compose run --rm spark spark/jobs/silver_observations.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

docker compose run --rm spark spark/jobs/gold.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
