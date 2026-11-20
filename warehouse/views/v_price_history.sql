-- Lowest price of a product on a store, for every day in Gold.
-- Contract: docs/data_contract.md -> v_price_history
CREATE OR REPLACE VIEW iceberg.gold.v_price_history AS
SELECT product_key,
       platform_key,
       dt,
       date_key,
       min(price) AS price
FROM iceberg.gold.fact_price
GROUP BY product_key, platform_key, dt, date_key;
