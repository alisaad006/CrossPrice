from spark.session import get_spark

spark = get_spark("gold")

spark.sql("""
CREATE OR REPLACE TABLE ice.gold.products_current USING iceberg AS
WITH ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY source, item_id ORDER BY scraped_at DESC) AS rn
  FROM ice.silver.observations
), latest AS (
  SELECT source, MAX(scraped_at) AS ts FROM ice.silver.observations GROUP BY source
)
SELECT r.source, r.item_id, r.title, r.price, r.currency, r.availability,
       r.rating, r.url, r.image_url,
       r.scraped_at AS last_seen_at,
       (r.scraped_at = l.ts) AS is_active
FROM ranked r JOIN latest l ON r.source = l.source
WHERE r.rn = 1
""")

spark.sql("""
CREATE OR REPLACE TABLE ice.gold.price_changes USING iceberg AS
SELECT source, item_id, scraped_at, prev_price, price, price - prev_price AS change
FROM (
  SELECT source, item_id, scraped_at, price,
         LAG(price) OVER (PARTITION BY source, item_id ORDER BY scraped_at) AS prev_price
  FROM ice.silver.observations WHERE price IS NOT NULL
) WHERE prev_price IS NOT NULL AND price <> prev_price
""")

spark.sql("""
CREATE OR REPLACE TABLE ice.gold.price_daily USING iceberg AS
SELECT source, item_id, CAST(scraped_at AS DATE) AS day,
       MIN(price) AS min_price, MAX(price) AS max_price, AVG(price) AS avg_price
FROM ice.silver.observations WHERE price IS NOT NULL
GROUP BY source, item_id, CAST(scraped_at AS DATE)
""")
