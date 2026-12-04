# Laptops

Laptops go through the same Bronze -> Silver -> Gold pipeline as phones, as category `laptops`.
They are collected by hand for now (not in the daily Airflow run), and the website still shows phones only.

```powershell
python scripts/run_amazon_ingestion.py --category laptops      # Bronze: bronze/amazon/laptops/dt=.../
python scripts/run_noon_ingestion.py --category laptops        # Bronze: bronze/noon/laptops/dt=.../ (real Chrome)
.\scripts\run_spark_job.ps1 spark_jobs/bronze_to_silver.py --category laptops --all
.\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --category laptops --all
```

| Layer | Where | Phones are |
|---|---|---|
| Bronze | `bronze/<source>/laptops/` | in `bronze/<source>/mobiles/` |
| Silver | `silver.products`, `silver.quarantine`, `silver.run_log` with `category = 'laptops'` | the same tables, `category = 'mobiles'`. A run replaces only its own category's rows of its days. |
| Gold | namespace **`gold_laptops`**: `fact_price`, `dim_product`, `dim_listing`, `dim_date`, `dim_platform`, `v_latest_prices`, `v_price_comparison`, `v_price_history`, `v_matched_products` + generic insights | namespace `gold` (what the API and the site read): untouched by a laptops run |

## What a laptop is in Silver (transform/laptops.py)

The series name ("IdeaPad Slim 3") is what the two stores write most differently, so the **model** is built from the
specs that set the price and that both stores always write:

| Title (shortened) | brand | model | storage |
|---|---|---|---|
| Lenovo IdeaPad Slim 3 ... Core i5-13420H / 8GB RAM / 512GB SSD | Lenovo | IdeaPad Core i5-13420H 8GB RAM | 512GB |
| HP Victus 15 ... Intel Core i7 13620H RTX 4050 6GB 16GB RAM 512GB SSD | HP | Victus Core i7-13620H RTX 4050 16GB RAM | 512GB |
| Apple MacBook Air ... 13 Inch ... M4 Chip ... 16GB RAM ... 256GB SSD | Apple | MacBook Air 13 M4 16GB RAM | 256GB |

- the series FAMILY (IdeaPad, Victus, ProBook, OmniBook, TUF ...), written the same way by both stores. The same
  specs come in very different machines: without it an HP ProBook 4 and an HP OmniBook 5 Flip (Core 7 150U, 16GB,
  512GB) were one "laptop" and the saving was really the price of another machine (first run, 1 Dec)
- processor: Intel Core iN-XXXXX / Core Ultra / Core N, AMD Ryzen, Apple M / A chips, Snapdragon X, Celeron ...
- a dedicated graphics card is part of the model (RTX / GTX / Quadro / RX); integrated graphics are not
- Apple: the line and the screen size (an Air and a Pro with the same chip are different machines)
- the series goes to `version`, for display. No processor or no memory -> no model -> quarantined (`missing_model`)

Same brand + model + storage + condition = the same laptop, so the comparison works like phones.

Query (Trino): `SELECT * FROM iceberg.gold_laptops.v_price_comparison ORDER BY saving DESC`

Changing how the model is built changes product keys: `gold_laptops.dim_product` keeps the old keys as unused rows
(nothing points at them; the fact and serving tables are rebuilt from Silver).

## Parser fixes (v3.19.0, 4 Dec 2026)

`transform/laptops.py`, from the full test of 3 Dec:

- **Graphics memory is not RAM.** "RTX 4050 6GB RAM" (sellers write that) no longer gives 6GB RAM: the size right
  after a graphics card is removed before RAM is read.
- **A Core iN number must be real.** 4 digits from gen 2 to 9 (8250U) or 10-14 (1145G7), 5 digits from 10 to 14
  (13650HX). "Core i7 3050" (the RTX 3050 next to it) and "i7-85120D" give just "Core i7". "3050 RTX" is read as a GPU.
- **The series decides the brand** for series only one maker uses: "HP Latitude 5420" is a Dell.
- **8th-gen Intel or older is refurbished.** No shop sells a new laptop with a 2017 processor (i5-8500, i5-2520M):
  listed as new, it is marked Refurbished, so it is not compared with new laptops.

Re-run laptops Silver → Gold for the days already loaded so the old rows are parsed again.
