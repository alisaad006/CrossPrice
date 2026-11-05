from spark.session import get_spark

spark = get_spark("create_tables")
for ns in ("bronze", "silver", "gold"):
    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS ice.{ns}")

spark.sql("""
CREATE TABLE IF NOT EXISTS ice.bronze.scrape_records (
  source string, dataset string, run_id string, run_started_at timestamp,
  source_file string, ingested_at timestamp, payload string
) USING iceberg PARTITIONED BY (days(run_started_at))""")

spark.sql("""
CREATE TABLE IF NOT EXISTS ice.silver.observations (
  source string, item_id string, run_id string, scraped_at timestamp,
  title string, price decimal(12,2), currency string, availability string,
  rating double, url string, image_url string
) USING iceberg PARTITIONED BY (days(scraped_at))""")

spark.sql("""
CREATE TABLE IF NOT EXISTS ice.silver.rejected_records (
  run_id string, payload string, reason string, rejected_at timestamp
) USING iceberg""")

# Tracks runs that have been fully processed (including runs whose records
# were all rejected), so they are never re-ingested on the next pipeline run.
spark.sql("""
CREATE TABLE IF NOT EXISTS ice.silver.processed_runs (
  run_id string, source string, processed_at timestamp
) USING iceberg""")
