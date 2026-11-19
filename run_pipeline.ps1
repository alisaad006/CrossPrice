# Start MinIO, the Iceberg REST catalog, and Trino before scraping.
# This also runs minio-init, which creates the raw/warehouse buckets.
docker compose up -d
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

uv run python -m scrapers.run amazon_scraper --max-pages 3
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

# Builds the Spark image (cached after the first run), then runs
# create_tables -> bronze -> silver -> gold inside one container.
# Stops at the first failing job.
docker compose --profile tools run --rm --build spark-pipeline
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
