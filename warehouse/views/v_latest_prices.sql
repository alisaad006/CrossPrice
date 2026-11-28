-- Cheapest offer per product per store on the latest day in Gold.
-- Contract: docs/data_contract.md -> v_latest_prices
CREATE OR REPLACE VIEW iceberg.gold.v_latest_prices AS
WITH latest AS (
    SELECT max(dt) AS dt
    FROM iceberg.gold.fact_price
),
ranked AS (
    SELECT f.product_key,
           f.platform_key,
           f.dt,
           f.price,
           f.listing_key,
           f.stock_status,
           count(*) OVER (PARTITION BY f.product_key, f.platform_key) AS listings,
           row_number() OVER (PARTITION BY f.product_key, f.platform_key
                              ORDER BY f.price, f.listing_key) AS rn
    FROM iceberg.gold.fact_price f
    JOIN latest l ON f.dt = l.dt
)
SELECT r.product_key,
       p.brand,
       p.model,
       p.storage,
       p.storage_gb,
       p.condition,
       r.platform_key,
       pl.platform_name,
       r.dt,
       r.price,
       dl.url,
       dl.image_url,
       dl.color,
       r.listings,
       coalesce(r.stock_status, 'unknown') AS stock_status
FROM ranked r
JOIN iceberg.gold.dim_product  p  ON p.product_key  = r.product_key
JOIN iceberg.gold.dim_platform pl ON pl.platform_key = r.platform_key
LEFT JOIN iceberg.gold.dim_listing dl ON dl.listing_key = r.listing_key
WHERE r.rn = 1;
