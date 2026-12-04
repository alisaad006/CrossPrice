"""The 4 serving tables (spark_jobs/gold_views.py) the API reads.

    RUN_SPARK_TESTS=1 python -m pytest tests/test_gold_views.py
"""

import os
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))

if os.getenv("RUN_SPARK_TESTS") != "1":
    pytest.skip("Spark tests are off - set RUN_SPARK_TESTS=1 to run them", allow_module_level=True)

pytest.importorskip("pyspark")
from pyspark.sql import SparkSession  # noqa: E402

from spark_jobs.gold_dims import build_dim_listing, build_dim_product  # noqa: E402
from spark_jobs.gold_tables import add_keys, build_dim_platform, build_fact_price  # noqa: E402
from spark_jobs.gold_views import SERVING_TABLES, build_serving  # noqa: E402
from spark_jobs.silver_to_gold import process  # noqa: E402
from tests.test_gold_contract import VIEWS  # noqa: E402


@pytest.fixture(scope="module")
def spark():
    s = (SparkSession.builder.master("local[1]").config("spark.sql.session.timeZone", "UTC")
         .config("spark.ui.enabled", "false").getOrCreate())
    yield s
    s.stop()


SCHEMA = ("source string, category string, source_product_id string, brand string, model string, "
          "storage_gb int, color string, condition string, price decimal(12,2), currency string, "
          "rating double, stock_status string, url string, image_url string, dt date")
D1, D2 = date(2026, 11, 18), date(2026, 11, 19)


def r(source, pid, model, gb, color, price, dt, condition="New"):
    return (source, "mobiles", pid, "Apple", model, gb, color, condition, Decimal(price), "EGP", 4.5, "in_stock",
            f"https://{source}.example/{pid}", None, dt)


@pytest.fixture(scope="module")
def serving(spark):
    rows = [
        r("amazon", "A17", "iPhone 17", 256, "Black", "70500", D1),          # older day: not "latest"
        r("amazon", "A17", "iPhone 17", 256, "Black", "69900", D2),
        r("noon", "N17a", "iPhone 17", 256, "Lavender", "72000", D2),
        r("noon", "N17b", "iPhone 17", 256, None, "73000", D2),               # 2nd Noon listing, dearer
        r("amazon", "A18", "iPhone 18 Pro", 2048, "Silver", "195999", D2),
        r("noon", "N18", "iPhone 18 Pro", 2048, "Silver", "195999", D2),      # tie -> amazon
        r("noon", "N16", "iPhone 16 Plus", 128, "White", "69999", D2),        # one store only
    ]
    keyed = add_keys(spark.createDataFrame(rows, SCHEMA))
    out = build_serving(build_fact_price(keyed, "r1"), build_dim_product(keyed), build_dim_listing(keyed),
                        build_dim_platform(spark))
    return {name: df.collect() for name, df in out.items()}, {name: df.columns for name, df in out.items()}


def test_columns_match_the_data_contract(serving):
    _, columns = serving
    assert set(columns) == set(VIEWS) == set(SERVING_TABLES)
    for name, cols in columns.items():
        assert cols == VIEWS[name], name


def test_latest_prices_cheapest_listing_per_store_on_the_latest_day(serving):
    rows = {(x["model"], x["platform_key"]): x for x in serving[0]["v_latest_prices"]}
    assert all(x["dt"] == D2 for x in rows.values())
    noon17 = rows[("iPhone 17", "noon")]
    assert (noon17["price"], noon17["listings"], noon17["color"], noon17["url"]) == \
        (Decimal("72000.00"), 2, "Lavender", "https://noon.example/N17a")
    assert rows[("iPhone 17", "amazon")]["price"] == Decimal("69900.00")
    assert rows[("iPhone 17", "amazon")]["platform_name"] == "Amazon.eg"
    assert len(rows) == 5
    assert noon17["stock_status"] == "in_stock"        # the cheapest listing's stock, carried to the API


def test_price_comparison_only_both_stores(serving):
    rows = {x["model"]: x for x in serving[0]["v_price_comparison"]}
    assert set(rows) == {"iPhone 17", "iPhone 18 Pro"}
    i17 = rows["iPhone 17"]
    assert (i17["cheapest_platform"], i17["saving"], i17["saving_pct"]) == ("amazon", Decimal("2100.00"), 2.9)
    assert (rows["iPhone 18 Pro"]["cheapest_platform"], rows["iPhone 18 Pro"]["saving"]) == ("amazon", Decimal("0.00"))
    assert rows["iPhone 18 Pro"]["storage"] == "2TB"


def test_price_history_all_days_lowest_per_store(serving):
    hist = {(x["dt"], x["platform_key"]): x["price"] for x in serving[0]["v_price_history"]
            if x["product_key"] == next(p["product_key"] for p in serving[0]["v_price_comparison"] if p["model"] == "iPhone 17")}
    assert hist == {(D1, "amazon"): Decimal("70500.00"), (D2, "amazon"): Decimal("69900.00"),
                    (D2, "noon"): Decimal("72000.00")}


def test_matched_products(serving):
    rows = {x["model"]: x for x in serving[0]["v_matched_products"]}
    i17 = rows["iPhone 17"]
    assert (i17["listings"], i17["platforms"], i17["colors"], i17["on_both_stores"]) == \
        (3, ["amazon", "noon"], ["Black", "Lavender"], True)
    assert (i17["first_seen"], i17["last_seen"]) == (D1, D2)
    assert rows["iPhone 16 Plus"]["on_both_stores"] is False


def test_full_job_writes_the_serving_tables(spark, tmp_path):
    rows = [r("amazon", "A17", "iPhone 17", 256, "Black", "69900", D2), r("noon", "N17a", "iPhone 17", 256, "Lavender", "72000", D2)]
    assert process(spark, spark.createDataFrame(rows, SCHEMA), run_id="r1", local_output=str(tmp_path)) == 0
    for name in SERVING_TABLES:
        assert (tmp_path / name).exists(), name
    comp = spark.read.parquet(f"{tmp_path}/v_price_comparison").collect()
    assert len(comp) == 1 and comp[0]["saving"] == Decimal("2100.00")


def test_a_store_missing_today_keeps_its_last_prices(spark):
    """Noon not scraped today: its prices from 2 days ago still show; a store 5 days old is dropped."""
    D0, D4 = date(2026, 11, 14), date(2026, 11, 21)
    rows = [r("amazon", "A17", "iPhone 17", 256, "Black", "69900", D4),
            r("noon", "N17", "iPhone 17", 256, "Lavender", "68000", D2)]          # 2 days older
    keyed = add_keys(spark.createDataFrame(rows, SCHEMA))
    out = build_serving(build_fact_price(keyed, "r"), build_dim_product(keyed), build_dim_listing(keyed), build_dim_platform(spark))
    latest = {(x.platform_key, x.dt) for x in out["v_latest_prices"].collect()}
    assert latest == {("amazon", D4), ("noon", D2)}
    comp = out["v_price_comparison"].collect()
    assert len(comp) == 1 and comp[0].cheapest_platform == "noon" and comp[0].dt == D4

    rows = [r("amazon", "A17", "iPhone 17", 256, "Black", "69900", D4),
            r("noon", "N17", "iPhone 17", 256, "Lavender", "68000", D0)]          # 7 days older: too old
    keyed = add_keys(spark.createDataFrame(rows, SCHEMA))
    out = build_serving(build_fact_price(keyed, "r"), build_dim_product(keyed), build_dim_listing(keyed), build_dim_platform(spark))
    assert {x.platform_key for x in out["v_latest_prices"].collect()} == {"amazon"}
    assert out["v_price_comparison"].count() == 0


def test_spikes_and_placeholder_prices_are_not_shown_as_today(spark):
    """v3.19.0: a +95% jump after a steady week, and a new 99,999 listing far above the other store, are left
    out of latest prices / comparison; v_price_history keeps them."""
    from datetime import timedelta
    from spark_jobs.gold_views import trusted_fact
    days = [date(2026, 11, 20) + timedelta(d) for d in range(8)]
    last = days[-1]
    rows = [r("amazon", "AP", "Poco F8 Pro", 512, "Black", "44000", d) for d in days[:-1]]
    rows += [r("amazon", "AP", "Poco F8 Pro", 512, "Black", "85645", last)]                   # spike
    rows += [r("noon", "NP", "Poco F8 Pro", 512, "Black", "43000", d) for d in days]
    rows += [r("noon", "NB", "ProBook", 256, None, "39000", d) for d in days]
    rows += [r("amazon", "AB", "ProBook", 256, None, "99999", last)]                          # placeholder, new
    rows += [r("amazon", "AQ", "iPhone 15", 128, None, "40000", d) for d in days[:-1]]
    rows += [r("amazon", "AQ", "iPhone 15", 128, None, "41000", last)]                        # normal move: kept
    keyed = add_keys(spark.createDataFrame(rows, SCHEMA))
    fact = build_fact_price(keyed, "r")
    out = build_serving(fact, build_dim_product(keyed), build_dim_listing(keyed), build_dim_platform(spark))
    latest = {(x.model, x.platform_key): (x.dt, float(x.price)) for x in out["v_latest_prices"].collect()}
    assert ("Poco F8 Pro", "amazon") not in latest and latest[("Poco F8 Pro", "noon")] == (last, 43000.0)
    assert ("ProBook", "amazon") not in latest
    assert latest[("iPhone 15", "amazon")] == (last, 41000.0)
    comp = {x.model: x for x in out["v_price_comparison"].collect()}
    assert "ProBook" not in comp and "Poco F8 Pro" not in comp
    hist = out["v_price_history"].filter("price > 80000").count()
    assert hist == 2                                                      # history is raw
    assert trusted_fact(fact).count() == fact.count() - 2
