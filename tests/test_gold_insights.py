"""Insight tables (spark_jobs/gold_insights.py) for the website's Insights page.

    RUN_SPARK_TESTS=1 python -m pytest tests/test_gold_insights.py
"""

import os
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))

if os.getenv("RUN_SPARK_TESTS") != "1":
    pytest.skip("Spark tests are off - set RUN_SPARK_TESTS=1 to run them", allow_module_level=True)

pytest.importorskip("pyspark")
from pyspark.sql import SparkSession  # noqa: E402

from spark_jobs.gold_dims import build_dim_listing, build_dim_product  # noqa: E402
from spark_jobs.gold_insights import INSIGHT_TABLES, build_insights  # noqa: E402
from spark_jobs.gold_tables import add_keys, build_fact_price  # noqa: E402

SCHEMA = ("source string, category string, source_product_id string, brand string, model string, "
          "storage_gb int, color string, condition string, price decimal(12,2), currency string, "
          "rating double, stock_status string, url string, image_url string, dt date")
D1, D5, D8 = date(2026, 11, 15), date(2026, 11, 19), date(2026, 11, 22)


@pytest.fixture(scope="module")
def spark():
    s = (SparkSession.builder.master("local[1]").config("spark.sql.session.timeZone", "UTC")
         .config("spark.ui.enabled", "false").getOrCreate())
    yield s
    s.stop()


def r(source, pid, model, gb, price, dt, color="Black", condition="New", stock="in_stock"):
    brand = "Samsung" if model.startswith("Galaxy") else "Apple"
    return (source, "mobiles", pid, brand, model, gb, color, condition, Decimal(price), "EGP", 4.5, stock,
            f"https://{source}.example/{pid}", None, dt)


ROWS = [
    # iPhone 15 128 New: amazon drops 40000 -> 36000 over the week, noon steady 38000
    r("amazon", "A15", "iPhone 15", 128, "40000", D1), r("amazon", "A15", "iPhone 15", 128, "39000", D5),
    r("amazon", "A15", "iPhone 15", 128, "36000", D8),
    r("noon", "N15", "iPhone 15", 128, "38000", D1), r("noon", "N15", "iPhone 15", 128, "38000", D8),
    # a 2nd Noon seller of the same phone, other color, dearer, low stock
    r("noon", "N15b", "iPhone 15", 128, "39500", D8, color="Pink", stock="low_stock"),
    # iPhone 15 256 New, only amazon: ladder step 128 -> 256
    r("amazon", "A15L", "iPhone 15", 256, "44000", D8),
    # iPhone 15 128 Refurbished: 27000 -> 25% under new (36000)
    r("amazon", "A15R", "iPhone 15", 128, "27000", D8, condition="Refurbished"),
    # iPhone 17 Pro Max New: noon rises 85000 -> 90000; amazon equal to noon on D8
    r("noon", "N17", "iPhone 17 Pro Max", 256, "85000", D5), r("noon", "N17", "iPhone 17 Pro Max", 256, "90000", D8),
    r("amazon", "A17", "iPhone 17 Pro Max", 256, "90000", D8, color="Silver", stock="out_of_stock"),
    # Samsung: Galaxy S25 Ultra on both stores (noon cheaper), Galaxy A56 only on amazon
    r("amazon", "AS25", "Galaxy S25 Ultra", 512, "70000", D8), r("noon", "NS25", "Galaxy S25 Ultra", 512, "68000", D8),
    r("amazon", "AA56", "Galaxy A56", 256, "18000", D8),
]


@pytest.fixture(scope="module")
def ins(spark):
    keyed = add_keys(spark.createDataFrame(ROWS, SCHEMA))
    out = build_insights(build_fact_price(keyed, "r1"), build_dim_product(keyed), build_dim_listing(keyed))
    return {k: [row.asDict() for row in v.collect()] for k, v in out.items()}


def test_all_tables_built(ins):
    assert set(INSIGHT_TABLES) <= set(ins)
    assert "v_quality_daily" not in ins      # no Silver tables given


def test_market_daily(ins):
    d8 = next(x for x in ins["v_market_daily"] if x["dt"] == D8)
    # on D8 three phones are on both stores: iPhone 15 128 (amazon 36000 < noon 38000), 17 PM (equal),
    # Galaxy S25 Ultra (noon 68000 < amazon 70000)
    assert d8["compared"] == 3 and d8["amazon_cheaper"] == 1 and d8["noon_cheaper"] == 1 and d8["same_price"] == 1
    assert d8["avg_saving"] == Decimal("1333.33")          # (2000 + 0 + 2000) / 3
    assert d8["noon_listings"] == 4 and d8["noon_products"] == 3
    d5 = next(x for x in ins["v_market_daily"] if x["dt"] == D5)
    assert d5["compared"] == 0 and d5["avg_saving"] is None


def test_price_moves(ins):
    moves = {(m["model"], m["storage_gb"], m["condition"], m["platform_key"]): m for m in ins["v_price_moves"]}
    a15 = moves[("iPhone 15", 128, "New", "amazon")]
    assert a15["before_dt"] == D1 and a15["price_before"] == Decimal("40000.00")
    assert a15["change"] == Decimal("-4000.00") and a15["change_pct"] == -10.0
    assert a15["min_price"] == Decimal("36000.00") and a15["max_price"] == Decimal("40000.00")
    assert a15["range_pct"] == 10.0 and a15["days_seen"] == 3
    n17 = moves[("iPhone 17 Pro Max", 256, "New", "noon")]
    assert n17["change"] == Decimal("5000.00")
    # a product seen on one day only has no "before"
    assert moves[("iPhone 15", 256, "New", "amazon")]["price_before"] is None


def test_generation_index_keeps_days_with_every_store(ins):
    # D1, D5 and D8 each have rows from both stores
    assert {x["dt"] for x in ins["v_generation_index"]} == {D1, D5, D8}


def test_generation_index_drops_incomplete_day(spark):
    rows = ROWS + [r("amazon", "A15", "iPhone 15", 128, "20000", date(2026, 11, 23))]   # noon not scraped
    keyed = add_keys(spark.createDataFrame(rows, SCHEMA))
    out = build_insights(build_fact_price(keyed, "r1"), build_dim_product(keyed), build_dim_listing(keyed))
    assert date(2026, 11, 23) not in {x["dt"] for x in out["v_generation_index"].collect()}


def test_generation_index(ins):
    g = {(x["dt"], x["generation"], x["condition"]): x for x in ins["v_generation_index"]}
    assert set(x["generation"] for x in ins["v_generation_index"]) == {"iPhone 15", "iPhone 17", "Galaxy S25", "Galaxy A56"}
    assert {x["brand"] for x in ins["v_generation_index"] if x["generation"] == "Galaxy S25"} == {"Samsung"}
    # D8 iPhone 15 new: 128 lowest 36000, 256 lowest 44000 -> avg 40000
    assert g[(D8, "iPhone 15", "new")]["avg_price"] == Decimal("40000.00")
    assert g[(D8, "iPhone 15", "new")]["products"] == 2


def test_storage_ladder(ins):
    step = next(x for x in ins["v_storage_ladder"]
                if x["model"] == "iPhone 15" and x["storage_gb"] == 256 and x["condition"] == "new")
    assert step["prev_gb"] == 128 and step["extra_price"] == Decimal("8000.00")
    assert step["price_per_extra_gb"] == 62.5


def test_condition_gap(ins):
    [gap] = ins["v_condition_gap"]
    assert gap["model"] == "iPhone 15" and gap["new_price"] == Decimal("36000.00")
    assert gap["refurbished_price"] == Decimal("27000.00") and gap["refurbished_discount_pct"] == 25.0
    assert gap["used_price"] is None


def test_price_bands(ins):
    bands = {(b["platform_key"], b["band"]): b["products"] for b in ins["v_price_bands"]}
    assert bands[("amazon", "20K-30K")] == 1        # refurbished 27000
    assert bands[("amazon", "30K-50K")] == 2
    assert bands[("amazon", "80K +")] == 1
    assert bands[("noon", "30K-50K")] == 1 and bands[("noon", "80K +")] == 1


def test_color_premium(ins):
    rows = [x for x in ins["v_color_premium"] if x["model"] == "iPhone 15"]
    pink = next(x for x in rows if x["color"] == "Pink")
    assert pink["cheapest_color_price"] == Decimal("36000.00") and pink["premium"] == Decimal("3500.00")
    assert {x["model"] for x in ins["v_color_premium"]} == {"iPhone 15", "iPhone 17 Pro Max"}


def test_competition_and_stock(ins):
    n15 = next(x for x in ins["v_competition"]
               if x["model"] == "iPhone 15" and x["platform_key"] == "noon" and x["condition"] == "New")
    assert n15["listings"] == 2 and n15["spread_pct"] == 3.8
    stock = {(s["platform_key"], s["stock_status"]): s["listings"] for s in ins["v_stock"]}
    assert stock[("noon", "low_stock")] == 1 and stock[("amazon", "out_of_stock")] == 1


def test_pipeline_and_silver_tables(spark):
    keyed = add_keys(spark.createDataFrame(ROWS, SCHEMA))
    q = spark.createDataFrame(
        [(D8, "noon", ["missing_price", "bad_storage"]), (D8, "noon", ["missing_price"])],
        "dt date, source string, quarantine_reasons array<string>")
    log = spark.createDataFrame(
        [("r1", datetime(2026, 11, 22, 6), "mobiles", D8, D8, 1, 100, 98, 96, 2, 0.02, "ok")],
        "run_id string, run_at timestamp, category string, first_day date, last_day date, days int, "
        "bronze_rows long, cleaned_rows long, valid_rows long, quarantine_rows long, quarantine_rate double, "
        "status string")
    out = build_insights(build_fact_price(keyed, "r1"), build_dim_product(keyed), build_dim_listing(keyed),
                         quarantine=q, run_log=log)
    quality = {x["reason"]: x["rows"] for x in out["v_quality_daily"].collect()}
    assert quality == {"missing_price": 2, "bad_storage": 1}
    assert out["v_runs"].count() == 1
    daily = {(x["dt"], x["platform_key"]): x["rows"] for x in out["v_pipeline_daily"].collect()}
    assert daily[(D8, "noon")] == 4 and daily[(D1, "amazon")] == 1


def test_brand_summary(ins):
    b = {x["brand"]: x for x in ins["v_brand_summary"]}
    assert set(b) == {"Apple", "Samsung"}
    sam = b["Samsung"]
    assert sam["phones"] == 2 and sam["amazon_phones"] == 2 and sam["noon_phones"] == 1
    assert sam["min_price"] == Decimal("18000.00") and sam["max_price"] == Decimal("68000.00")
    assert sam["on_both"] == 1 and sam["noon_cheaper"] == 1 and sam["avg_gap"] == Decimal("2000.00")
    assert b["Apple"]["on_both"] == 2


def test_generation_names_for_every_brand(spark):
    from pyspark.sql import functions as F
    from spark_jobs.gold_insights import _generation
    names = ["iPhone 15 Pro Max", "iPhone 16e", "Galaxy S25 Ultra", "Galaxy S25 Plus", "Galaxy Z Fold 7", "Redmi Note 14 Pro+",
             "Oppo Reno 14 F", "Huawei nova 13i", "Infinix Hot 60 Pro+", "Honor X9c", "Poco X7 Pro"]
    got = [r[0] for r in spark.createDataFrame([(n,) for n in names], "m string").select(_generation(F.col("m"))).collect()]
    assert got == ["iPhone 15", "iPhone 16", "Galaxy S25", "Galaxy S25", "Galaxy Z Fold 7", "Redmi Note 14",
                   "Oppo Reno 14", "Huawei nova 13i", "Infinix Hot 60", "Honor X9c", "Poco X7"]
