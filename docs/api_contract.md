# CrossPrice API contract

Read-only JSON API over the Gold serving tables (`iceberg.gold.v_*`, see [`data_contract.md`](data_contract.md) section 2).
Code: `api/` (FastAPI). Tests: `tests/test_api.py`.

- **Base URL:** `http://localhost:8000/api` (the frontend reads it from `VITE_API_BASE_URL`).
- **Interactive docs:** `http://localhost:8000/api/docs`
- **Methods:** `GET` only. No authentication (public price data).
- **Data freshness:** Gold is rebuilt once a day; the API caches each answer for `API_CACHE_SECONDS` (default 60).
- **Prices:** EGP, numbers (not strings). Dates: `YYYY-MM-DD`. `condition`: `new`, `refurbished` or `used`.
- **Store ids:** `amazon`, `noon`. `product_key`: 16 lowercase hex characters (same key as Gold).

## Errors

| Status | When | Body |
| --- | --- | --- |
| 404 | `product_key` not in Gold | `{"detail": "Product not found."}` |
| 422 | bad parameter (key format, `days`, `limit`) | FastAPI validation details |
| 503 | Trino / Gold not reachable | `{"detail": "Prices are temporarily unavailable."}` |

## GET /health

`200 {"status": "ok", "latest_date": "2026-11-19"}` or `503 {"status": "down"}`.

## GET /offers

Cheapest offer **per product per store** on Gold's latest day (`v_latest_prices`). The frontend groups these by
`product_key`. Field names are the ones `frontend/src/lib/adapter.ts` reads.

```json
[
  {
    "product_key": "0ae588064346c810",
    "source": "noon",
    "store_name": "Noon",
    "source_product_id": "0ae588064346c810",
    "title": "Apple iPhone 15 128GB",
    "brand": "Apple",
    "model": "iPhone 15",
    "storage": "128GB",
    "storage_gb": 128,
    "color": "Black",
    "condition": "new",
    "price": 44500.0,
    "currency": "EGP",
    "stock_status": "in_stock",          // in_stock | low_stock | out_of_stock | unknown (store card did not say)
    "listings": 1,
    "url": "https://www.noon.com/...",
    "image_url": "https://...",
    "dt": "2026-11-19"
  }
]
```

`listings` = how many listings that store has for the product that day; the offer shown is the cheapest one.

## GET /products?on_both_stores=true|false

Every product (`v_matched_products`). Without the parameter: all products.

```json
[{"product_key": "0ae588064346c810", "brand": "Apple", "model": "iPhone 15", "storage": "128GB",
  "storage_gb": 128, "condition": "new", "listings": 3, "platforms": ["amazon", "noon"],
  "colors": ["Black"], "on_both_stores": true, "first_seen": "2026-11-17", "last_seen": "2026-11-19"}]
```

## GET /products/{product_key}

One product (same fields as `/products`) plus `offers`: its offers on the latest day, cheapest first
(same fields as `/offers`). `404` if the key is unknown.

## GET /products/{product_key}/history?days=30

Lowest price per store per day, for the last `days` days that Gold has (1-365, default 30; the window ends on
Gold's latest day, not today). A store with no price that day is `null`.

```json
[{"date": "2026-11-17", "amazon": 46000.0, "noon": 45500.0},
 {"date": "2026-11-18", "amazon": 45500.0, "noon": null}]
```

## GET /comparison?limit=50

Products sold by both stores on the latest day, biggest saving first (`v_price_comparison`). `limit` 1-500.

```json
[{"product_key": "0ae588064346c810", "brand": "Apple", "model": "iPhone 15", "storage": "128GB",
  "storage_gb": 128, "condition": "new", "dt": "2026-11-19", "amazon_price": 45000.0,
  "noon_price": 44500.0, "cheapest_platform": "noon", "saving": 500.0, "saving_pct": 1.1}]
```

`cheapest_platform` is `amazon` on a tie. `saving_pct` = saving / higher price x 100, one decimal.

## GET /ask?q=...  (assistant)

A question in Arabic, English or Franco, answered from today's prices by the CrossPrice assistant
(see [`assistant.md`](assistant.md)). `q`: 1-200 characters. Optional follow-up context from the previous reply:
`model` (e.g. `iPhone 17 Pro Max`), `storage_gb`, `condition` (`new|used|refurbished`).

Reply: `intent` (`cheapest`, `price`, `compare`, `history`, `deals`, `browse`, `other`), `confidence`, `lang` (`ar|en`),
`entities` (model, storage_gb, condition, store, max_price), `answer` (text), `offers` (same fields as `/offers`),
`history` (`[{date, amazon, noon}]` for history questions), `rows`, `context` (send back for follow-ups).
503 if the model file is missing.

## GET /insights  (Insights page)

Everything the website's Insights page draws, in one response. Each key is the rows of one Gold insight table
(columns: [`data_contract.md`](data_contract.md) section 2b); `condition` is lower-case like the other endpoints.

| key | table | what it holds |
| --- | --- | --- |
| `stores` | v_latest_prices | offers per store on its newest day |
| `market_daily` | v_market_daily | per day: products/listings per store, how often each store is cheaper, average gap |
| `price_moves` | v_price_moves | per product per store: price now vs. about a week ago, min/max of the last 30 days |
| `generation_index` | v_generation_index | per day, generation, condition: average and lowest price |
| `storage_ladder` | v_storage_ladder | cost of each step up in storage, and per extra GB |
| `condition_gap` | v_condition_gap | new vs. refurbished vs. used for the same phone |
| `price_bands` | v_price_bands | phones per price band per store |
| `color_premium` | v_color_premium | colors dearer than the cheapest color of the same phone |
| `competition` | v_competition | listings per phone per store and the price spread between them |
| `stock` | v_stock | listings per stock status per store |
| `brand_summary` | v_brand_summary | per brand: phones, phones and listings per store, lowest/average/median/highest price, phones on both stores and which store is cheaper, average gap |

`missing`: names of sections whose table does not exist yet (that key is `null`; they appear after the next Gold run).
503 only when every table fails (Trino down).

## GET /insights/pipeline  (Data monitor tab)

`pipeline_daily` (v_pipeline_daily: rows and products per day per store in Gold), `quality_daily` (v_quality_daily:
quarantined rows per day, store and reason), `runs` (v_runs: the last 60 Silver runs), `missing` as above.

## Settings (environment)

| Variable | Default | Meaning |
| --- | --- | --- |
| `TRINO_HOST` / `TRINO_PORT` | `localhost` / `8085` (compose: `trino` / `8080`) | where Trino is |
| `TRINO_CATALOG` / `TRINO_SCHEMA` | `iceberg` / `gold` | tables the API reads |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | sites allowed to call the API from a browser |
| `API_CACHE_SECONDS` | `60` | how long an answer is reused |
| `API_PORT` | `8000` | host port (docker-compose) |

## Laptops (v3.17.0)

Every data endpoint (`/health`, `/offers`, `/products`, `/products/{key}`, `/products/{key}/history`, `/comparison`,
`/insights`, `/insights/pipeline`) takes `?category=mobiles|laptops`. Without it the answer is about phones, as before.
`laptops` reads Gold namespace `gold_laptops` (env `TRINO_LAPTOPS_SCHEMA`); the response shapes are the same.
Insights for laptops hold only the generic sections (no generations, storage ladder, price bands or colours: those
come back as `null` and are listed in `missing`). `/ask` (the assistant) answers about phones only.
Unknown category: 422.
