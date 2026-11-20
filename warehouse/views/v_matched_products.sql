-- Every product with its listings and whether both stores sell it.
-- Contract: docs/data_contract.md -> v_matched_products
CREATE OR REPLACE VIEW iceberg.gold.v_matched_products AS
WITH facts AS (
    SELECT product_key,
           count(DISTINCT listing_key) AS listings,
           array_sort(array_agg(DISTINCT platform_key)) AS platforms,
           min(dt) AS first_seen,
           max(dt) AS last_seen
    FROM iceberg.gold.fact_price
    GROUP BY product_key
),
colors AS (
    SELECT product_key,
           array_sort(array_agg(DISTINCT color) FILTER (WHERE color IS NOT NULL)) AS colors
    FROM iceberg.gold.dim_listing
    GROUP BY product_key
)
SELECT f.product_key,
       p.brand,
       p.model,
       p.storage,
       p.storage_gb,
       p.condition,
       f.listings,
       f.platforms,
       coalesce(c.colors, CAST(ARRAY[] AS ARRAY(VARCHAR))) AS colors,
       contains(f.platforms, 'amazon') AND contains(f.platforms, 'noon') AS on_both_stores,
       f.first_seen,
       f.last_seen
FROM facts f
JOIN iceberg.gold.dim_product p ON p.product_key = f.product_key
LEFT JOIN colors c ON c.product_key = f.product_key;
