from pyspark.sql.functions import col, current_timestamp, from_json, lit

from spark.session import get_spark

spark = get_spark("silver_observations")
schema = (
    "item_id string, title string, price decimal(12,2), currency string, "
    "url string, availability string, rating double, image_url string"
)

# A run is processed once, even when every record in it is rejected. Using
# silver.observations alone would never mark such a run as done, so its
# rejected rows would be appended again on every pipeline run.
new = spark.sql("""
  SELECT b.* FROM ice.bronze.scrape_records b
  WHERE NOT EXISTS (
    SELECT 1 FROM ice.silver.processed_runs p WHERE p.run_id = b.run_id
  )
""").cache()

parsed = new.withColumn("p", from_json("payload", schema))
is_good = "p.item_id IS NOT NULL AND p.title IS NOT NULL"

good = (
    parsed.where(is_good)
    .select("source", "run_id", col("run_started_at").alias("scraped_at"), "p.*")
    .dropDuplicates(["source", "item_id", "run_id"])
)
bad = (
    parsed.where(f"NOT ({is_good})")
    .select(
        "run_id",
        "payload",
        lit("missing item_id or title").alias("reason"),
        current_timestamp().alias("rejected_at"),
    )
    .dropDuplicates(["run_id", "payload"])
)

good.createOrReplaceTempView("staged")
spark.sql("""
  MERGE INTO ice.silver.observations t USING staged s
  ON t.source = s.source AND t.item_id = s.item_id AND t.run_id = s.run_id
  WHEN NOT MATCHED THEN INSERT *
""")

# Guard against a previous partial run having already written the same reject.
bad.createOrReplaceTempView("rejected")
spark.sql("""
  INSERT INTO ice.silver.rejected_records
  SELECT s.* FROM rejected s
  WHERE NOT EXISTS (
    SELECT 1 FROM ice.silver.rejected_records r
    WHERE r.run_id = s.run_id AND r.payload = s.payload
  )
""")

# Mark the run as done only after its good and rejected rows are written.
new.select("source", "run_id").distinct().withColumn(
    "processed_at", current_timestamp()
).writeTo("ice.silver.processed_runs").append()

new.unpersist()
