-- Products sold by both stores on the latest day, side by side.
-- Contract: docs/data_contract.md -> v_price_comparison
CREATE OR REPLACE VIEW iceberg.gold.v_price_comparison AS
WITH latest AS (
    SELECT max(dt) AS dt
    FROM iceberg.gold.fact_price
),
lowest AS (
    SELECT f.product_key,
           f.platform_key,
           f.dt,
           min(f.price) AS price
    FROM iceberg.gold.fact_price f
    JOIN latest l ON f.dt = l.dt
    GROUP BY f.product_key, f.platform_key, f.dt
),
both AS (
    SELECT product_key,
           dt,
           max(CASE WHEN platform_key = 'amazon' THEN price END) AS amazon_price,
           max(CASE WHEN platform_key = 'noon'   THEN price END) AS noon_price
    FROM lowest
    GROUP BY product_key, dt
    HAVING max(CASE WHEN platform_key = 'amazon' THEN 1 ELSE 0 END) = 1
       AND max(CASE WHEN platform_key = 'noon'   THEN 1 ELSE 0 END) = 1
)
SELECT b.product_key,
       p.brand,
       p.model,
       p.storage,
       p.storage_gb,
       p.condition,
       b.dt,
       b.amazon_price,
       b.noon_price,
       CASE WHEN b.amazon_price <= b.noon_price THEN 'amazon' ELSE 'noon' END AS cheapest_platform,
       abs(b.amazon_price - b.noon_price) AS saving,
       CAST(round(abs(b.amazon_price - b.noon_price) * 100.0
                  / nullif(greatest(b.amazon_price, b.noon_price), 0), 1) AS double) AS saving_pct
FROM both b
JOIN iceberg.gold.dim_product p ON p.product_key = b.product_key;
