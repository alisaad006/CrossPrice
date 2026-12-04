# CrossPrice Gold layer: data contract

This is the promise between the data side (George, Ali) and the API (Ibrahim).
The API reads **only the four views** in section 2, never the raw tables.
Any change to a view name or column is made here first and told to Ibrahim the same day.

All objects live in the Iceberg catalog: `lake.gold` in Spark = `iceberg.gold` in Trino.
Example rows are **illustrative** (made-up listing ids), keys are computed with the real key rule.


## 1. Tables

### dim_platform

- **Purpose:** one row per store.
- **Grain:** one row per store. **Key:** `platform_key` (the Silver `source` value, no hash).
- **Refresh:** rewritten whole (createOrReplace) on every Gold run.

| Column        | Type   | Meaning                |
| ------------- | ------ | ---------------------- |
| platform_key  | string | PK: `amazon` or `noon` |
| platform_name | string | `Amazon.eg`, `Noon`    |
| base_url      | string | store home page        |
| country       | string | `EG`                   |
| currency      | string | `EGP`                  |

Example: `amazon | Amazon.eg | https://www.amazon.eg | EG | EGP`

### dim_date

- **Purpose:** calendar for date filters and charts.
- **Grain:** one row per calendar day, 2026-01-01 to 2027-12-31 (the range grows to whole calendar years when Silver has days outside it). **Key:** `date_key`.
- **Refresh:** rewritten whole on every Gold run.

| Column                    | Type    | Meaning                             |
| ------------------------- | ------- | ----------------------------------- |
| date_key                  | int     | PK: date as `YYYYMMDD` (20261119)   |
| date                      | date    | the day                             |
| year, quarter, month, day | int     | calendar parts                      |
| month_name                | string  | `November`                          |
| day_of_week               | int     | 1 = Monday ... 7 = Sunday           |
| day_name                  | string  | `Thursday`                          |
| is_weekend                | boolean | true on Friday and Saturday (Egypt) |

Example: `20261119 | 2026-11-19 | 2026 | 4 | 11 | 19 | November | 4 | Thursday | false`

### fact_price

- **Purpose:** the price of every listing on every day.
- **Grain:** one row per listing per day (`listing_key` + `dt`), partitioned by `dt`.
- **Source:** `silver.products` only. Quarantined rows never reach Gold.
- **Refresh:** whole days are replaced (never appended) in one atomic commit; running a day twice gives the same rows.

| Column       | Type          | Meaning                                                                                                                                                                         |
| ------------ | ------------- | ------- |
| date_key     | int           | FK to dim_date                                                                                                                                                                  |
| dt           | date          | the day (partition)                                                                                                                                                             |
| listing_key  | string        | FK to dim_listing: first 16 hex chars of sha256(`source` and `source_product_id`, joined by a pipe) |
| product_key  | string        | FK to dim_product: first 16 hex chars of sha256(category, brand, canonical model, storage_gb, condition), lower-cased; color is not part of it (see section 3) |
| platform_key | string        | FK to dim_platform                                                                                                                                                              |
| price        | decimal(12,2) | price in `currency`                                                                                                                                                             |
| currency     | string        | `EGP`                                                                                                                                                                           |
| rating       | double        | store rating 0-5, may be null                                                                                                                                                   |
| stock_status | string        | `in_stock`, `low_stock`, `out_of_stock`, `unknown`                                                                                                                              |
| gold_run_id  | string        | id of the Gold run that wrote the row                                                                                                                                           |
| loaded_at    | timestamp     | UTC time of the write                                                                                                                                                           |

Example: `20261119 | 2026-11-19 | e9e3c3505e6b0d35 | 0ae588064346c810 | amazon | 45000.00 | EGP | 4.5 | in_stock | 20261119T230501Z_ab12cd34 | 2026-11-19 23:05:12`

### dim_product (built by Ali)

- **Purpose:** one row per phone model/storage/condition, the same on both stores.
- **Grain:** one row per `product_key`. **Refresh:** MERGE INTO (new keys inserted; `last_seen` updated).

| Column                | Type   | Meaning                                           |
| --------------------- | ------ | ------------------------------------------------- |
| product_key           | string | PK                                                |
| category              | string | `mobiles`                                         |
| brand, model          | string | normalized                                        |
| storage               | string | e.g. `128GB`                                      |
| storage_gb            | int    | e.g. 128                                          |
| condition             | string | `New`, `Used`, `Refurbished`                      |
| first_seen, last_seen | date   | first and last day the product appeared in Silver |

Example: `0ae588064346c810 | mobiles | Apple | iPhone 15 | 128GB | 128 | New | 2026-11-17 | 2026-11-19`

### dim_listing (built by Ali)

- **Purpose:** one row per listing on one store.
- **Grain:** one row per `listing_key`. **Refresh:** MERGE INTO (new keys inserted; `last_seen`, url, image_url updated).

| Column                | Type   | Meaning                                 |
| --------------------- | ------ | --------------------------------------- |
| listing_key           | string | PK                                      |
| product_key           | string | FK to dim_product                       |
| platform_key          | string | FK to dim_platform                      |
| source_product_id     | string | the store's own id (ASIN, Noon id)      |
| color                 | string | may be null                             |
| url, image_url        | string | listing page and picture                |
| first_seen, last_seen | date   | first and last day the listing appeared |

Example: `e9e3c3505e6b0d35 | 0ae588064346c810 | amazon | B0EXAMPLE01 | Black | https://www.amazon.eg/dp/B0EXAMPLE01 | https://... | 2026-11-17 | 2026-11-19`

## 2. Views (the API reads only these)

The four objects below are **tables** that `silver_to_gold.py` rebuilds at the end of every run, from all of Gold
(`spark_jobs/gold_views.py`). They behave like views for the API: same names, same columns, always current
after the nightly run. Reason: our Iceberg REST catalog (`tabulario/iceberg-rest:0.6.0`) has no view support,
so `CREATE VIEW` fails in Trino. The Trino definitions are kept in `warehouse/views/*.sql`; if the catalog is
upgraded to one with views, drop the four tables and run `.\scripts\create_gold_views.ps1`.
`tests/test_gold_views.py` checks that the tables have exactly the columns listed here.

### v_latest_prices

- **Purpose:** cheapest offer per product per store on the latest day in Gold.
- **Grain:** one row per `product_key` + `platform_key` (on the latest `dt`). If two listings have the same lowest price, the one with the smaller `listing_key` is shown.
- **Refresh:** rebuilt by every Gold run.

| Column                | Type          | Meaning                                                                     |
| --------------------- | ------------- | --------------------------------------------------------------------------- |
| product_key           | varchar       | product id                                                                  |
| brand, model, storage | varchar       | product attributes                                                          |
| storage_gb            | integer       | storage in GB                                                               |
| condition             | varchar       | `New`, `Used`, `Refurbished`                                                |
| platform_key          | varchar       | `amazon` or `noon`                                                          |
| platform_name         | varchar       | `Amazon.eg` or `Noon`                                                       |
| dt                    | date          | the latest day                                                              |
| price                 | decimal(12,2) | lowest price of the product on that store that day                          |
| url                   | varchar       | url of the cheapest listing (null if the listing is missing in dim_listing) |
| image_url             | varchar       | image of the cheapest listing                                               |
| color                 | varchar       | color of the cheapest listing (may be null)                                 |
| listings              | bigint        | how many listings the store has for the product that day                    |
| stock_status          | varchar       | stock of the cheapest listing: `in_stock`, `low_stock`, `out_of_stock`, `unknown` |

Example: `0ae588064346c810 | Apple | iPhone 15 | 128GB | 128 | New | amazon | Amazon.eg | 2026-11-19 | 45000.00 | https://www.amazon.eg/dp/B0EXAMPLE01 | https://... | Black | 2 | in_stock`

### v_price_comparison

- **Purpose:** products sold by both stores on the latest day, side by side.
- **Grain:** one row per product (only products on both stores). **Refresh:** rebuilt by every Gold run.

| Column                             | Type          | Meaning                                           |
| ---------------------------------- | ------------- | ------------------------------------------------- |
| product_key, brand, model, storage | varchar       | product                                           |
| storage_gb                         | integer       | storage in GB                                     |
| condition                          | varchar       | condition                                         |
| dt                                 | date          | the latest day                                    |
| amazon_price, noon_price           | decimal(12,2) | lowest price on each store                        |
| cheapest_platform                  | varchar       | `amazon` or `noon` (a tie gives `amazon`)         |
| saving                             | decimal(13,2) | absolute price difference in EGP                  |
| saving_pct                         | double        | saving / higher price x 100, rounded to 1 decimal |

Example: `0ae588064346c810 | Apple | iPhone 15 | 128GB | 128 | New | 2026-11-19 | 45000.00 | 44500.00 | noon | 500.00 | 1.1`

### v_price_history

- **Purpose:** price curve of a product on each store.
- **Grain:** one row per `product_key` + `platform_key` + `dt` (all days). **Refresh:** rebuilt by every Gold run.

| Column       | Type          | Meaning               |
| ------------ | ------------- | --------------------- |
| product_key  | varchar       | product               |
| platform_key | varchar       | store                 |
| dt           | date          | the day               |
| date_key     | integer       | `YYYYMMDD` of `dt`    |
| price        | decimal(12,2) | lowest price that day |

Example: `0ae588064346c810 | noon | 2026-11-19 | 20261119 | 44500.00`

### v_matched_products

- **Purpose:** every product with its listings and whether both stores sell it.
- **Grain:** one row per `product_key`. **Refresh:** rebuilt by every Gold run.

| Column                             | Type           | Meaning                                                                  |
| ---------------------------------- | -------------- | ------------------------------------------------------------------------ |
| product_key, brand, model, storage | varchar        | product                                                                  |
| storage_gb                         | integer        | storage in GB                                                            |
| condition                          | varchar        | condition                                                                |
| listings                           | bigint         | number of distinct listings that have a price in fact_price              |
| platforms                          | array(varchar) | stores that sell it, sorted                                              |
| colors                             | array(varchar) | colors seen in dim_listing, sorted, nulls left out (empty array if none) |
| on_both_stores                     | boolean        | true when both stores sell it                                            |
| first_seen, last_seen              | date           | first and last day the product has a price in fact_price                 |

Example: `0ae588064346c810 | Apple | iPhone 15 | 128GB | 128 | New | 2 | [amazon, noon] | [Black] | true | 2026-11-17 | 2026-11-19`

## 2b. Insight tables (the Insights page)

Built by `spark_jobs/gold_insights.py` at the end of every Gold run (same place and rules as the views above:
tables, rebuilt from all of Gold; `--serving-only` rebuilds them without reprocessing a day). "Latest" means each
store's newest day, at most 3 days older than the newest day overall (like v_latest_prices).

| Table | Grain | Columns |
| --- | --- | --- |
| v_market_daily | dt | amazon_products, noon_products, amazon_listings, noon_listings, compared, amazon_cheaper, noon_cheaper, same_price, avg_saving (EGP), avg_saving_pct |
| v_price_moves | product + store | product columns, platform_key, now_dt, price_now, before_dt, price_before (earliest day in the 7 days before now_dt, null if none), change, change_pct, min_price, max_price, range_pct, days_seen (last 30 days) |
| v_generation_index | dt + generation + condition | avg_price, min_price, products. Generation = "iPhone 15" from "iPhone 15 Pro Max". Only days on which every store was scraped |
| v_storage_ladder | model + condition + storage | product_key, price (lowest of both stores), prev_gb, extra_price, price_per_extra_gb |
| v_condition_gap | model + storage | new_price, refurbished_price, used_price, refurbished_discount_pct, used_discount_pct (only phones sold new and in another condition) |
| v_price_bands | store + band | band (`< 30K`, `30K-50K`, `50K-80K`, `80K +`), band_order, products |
| v_color_premium | product + color | price, cheapest_color_price, premium, premium_pct, colors (only products with 2+ colors) |
| v_competition | product + store | listings, min_price, max_price, spread_pct |
| v_stock | store + stock_status | listings |
| v_pipeline_daily | dt + store | rows, products, loaded_at |
| v_quality_daily | dt + store + reason | rows (from silver.quarantine; one row per failed check) |
| v_runs | run | the last 60 rows of silver.run_log |

## 3. Rules

- **Matching rule** (`transform/product_matching.py`): two listings are the same product when category, brand, model, storage_gb and condition match. Color, SIM type and region version are ignored. Model names are made comparable first (`iPhone 17 Promax` = `iPhone 17 Pro Max`, `Renewed` = `Refurbished`). Check the result on real data with `spark_jobs/matching_report.py`.
- Keys are deterministic (same input, same key). When the matching rule changes, product keys can change; `--all` rebuilds every day of `fact_price`, and dim_product / dim_listing pick up the new keys (old keys stay in the dims but no fact row points to them).
- Gold only reads Silver; quarantined rows never reach Gold.
- A Gold run writes nothing if any quality check fails (see `spark_jobs/gold_checks.py`).

## Trusted prices (v3.19.0, 4 Dec 2026)

`spark_jobs/gold_views.trusted_fact` drops (product, store, day) prices that are almost certainly wrong before
`v_latest_prices`, `v_price_comparison` and every insight are built. `v_price_history` keeps the raw prices.

- **A.** the day's lowest price is more than 1.6× (or less than ⅓ of) the median of that store's previous 14 days,
  when there are at least 3 of them (Poco F8 Pro on Amazon: +95% in a week).
- **B.** on a day both stores sell the product and one is more than 1.4× the other, the expensive side is dropped
  when it is new (fewer than 3 days seen) or looks like a placeholder (99,999 / 98,888 / 11,111).

A dropped price hides that product on that store for the day; it comes back the next day its price is normal.
