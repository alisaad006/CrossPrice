"""Unit tests for the Gold layer (spark_jobs/gold_tables.py).

    RUN_SPARK_TESTS=1 python -m pytest tests/test_gold.py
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

from spark_jobs.gold_tables import (FACT_COLUMNS, add_keys, build_dim_date,  # noqa: E402
                                    build_dim_platform, build_fact_price)


@pytest.fixture(scope="module")
def spark():
    s = (SparkSession.builder.master("local[1]").config("spark.sql.session.timeZone", "UTC")
         .config("spark.ui.enabled", "false").getOrCreate())
    yield s
    s.stop()


SILVER_SCHEMA = ("source string, category string, source_product_id string, brand string, model string, "
                 "storage_gb int, condition string, price decimal(12,2), currency string, rating double, "
                 "stock_status string, dt date")


def silver_sample(spark):
    d = date(2026, 11, 19)
    rows = [
        ("amazon", "mobiles", "A1", "Apple", "iPhone 15", 128, "new", Decimal("45000.00"), "EGP", 4.5, "in_stock", d),
        ("amazon", "mobiles", "A2", "Samsung", "Galaxy S24", 256, "new", Decimal("38000.50"), "EGP", None, "in_stock", d),
        ("amazon", "mobiles", "A3", "Apple", "iPhone 15", 256, "new", Decimal("52000.00"), "EGP", 4.0, "out_of_stock", d),
        ("noon", "mobiles", "N1", "Apple", "iPhone 15", 128, "new", Decimal("44500.00"), "EGP", 4.6, "in_stock", d),
        ("noon", "mobiles", "N2", "Samsung", "Galaxy S24", 256, "new", Decimal("37900.00"), "EGP", None, "in_stock", d),
        ("noon", "mobiles", "N3", "Xiaomi", "Redmi Note 13", 128, "new", Decimal("9500.00"), "EGP", 4.2, "in_stock", d),
    ]
    return spark.createDataFrame(rows, SILVER_SCHEMA)


# ---------------- dim_date ----------------

def test_dim_date_row_count_for_the_range(spark):
    # 2026 and 2027 are not leap years: 365 + 365 days
    assert build_dim_date(spark).count() == 730


def test_dim_date_range_and_no_duplicate_days(spark):
    df = build_dim_date(spark)
    first, last = df.agg({"date": "min"}).collect()[0][0], df.agg({"date": "max"}).collect()[0][0]
    assert (first, last) == (date(2026, 1, 1), date(2027, 12, 31))
    assert df.select("date_key").distinct().count() == 730


def test_dim_date_key_format(spark):
    rows = {r["date"]: r for r in build_dim_date(spark).collect()}
    r = rows[date(2026, 11, 19)]
    assert r["date_key"] == 20261119 and isinstance(r["date_key"], int)
    assert (r["year"], r["quarter"], r["month"], r["day"]) == (2026, 4, 11, 19)
    assert r["month_name"] == "November"


def test_dim_date_friday_and_saturday_are_weekend(spark):
    rows = {r["date"]: r for r in build_dim_date(spark).collect()}
    # 2026-11-19 is a Thursday
    expected = {
        date(2026, 11, 16): ("Monday", 1, False),
        date(2026, 11, 17): ("Tuesday", 2, False),
        date(2026, 11, 18): ("Wednesday", 3, False),
        date(2026, 11, 19): ("Thursday", 4, False),
        date(2026, 11, 20): ("Friday", 5, True),
        date(2026, 11, 21): ("Saturday", 6, True),
        date(2026, 11, 22): ("Sunday", 7, False),
    }
    for d, (name, num, weekend) in expected.items():
        assert (rows[d]["day_name"], rows[d]["day_of_week"], rows[d]["is_weekend"]) == (name, num, weekend), d


# ---------------- dim_platform ----------------

def test_dim_platform_two_stores(spark):
    rows = {r["platform_key"]: r for r in build_dim_platform(spark).collect()}
    assert set(rows) == {"amazon", "noon"}
    assert rows["amazon"]["platform_name"] == "Amazon.eg" and rows["amazon"]["base_url"] == "https://www.amazon.eg"
    assert rows["noon"]["base_url"] == "https://www.noon.com/egypt-en/"
    assert all(r["country"] == "EG" and r["currency"] == "EGP" for r in rows.values())


# ---------------- fact_price ----------------

def test_fact_price_same_row_count_keys_filled_grain_unique(spark):
    silver = silver_sample(spark)
    fact = build_fact_price(add_keys(silver), "20261119T230501Z_ab12cd34")
    assert fact.count() == silver.count() == 6
    assert fact.columns == FACT_COLUMNS
    for c in ("product_key", "listing_key", "platform_key", "date_key"):
        assert fact.filter(f"{c} IS NULL OR trim(cast({c} as string)) = ''").count() == 0
    assert fact.select("listing_key", "dt").distinct().count() == 6


def test_fact_price_values_and_types(spark):
    fact = build_fact_price(add_keys(silver_sample(spark)), "run1")
    types = dict(fact.dtypes)
    assert types["price"] == "decimal(12,2)" and types["date_key"] == "int" and types["dt"] == "date"
    assert types["loaded_at"] == "timestamp"
    r = fact.collect()[0]
    assert r["date_key"] == 20261119 and r["gold_run_id"] == "run1" and len(r["listing_key"]) == 16


def test_platform_key_is_the_source(spark):
    fact = build_fact_price(add_keys(silver_sample(spark)), "run1")
    assert {r[0] for r in fact.select("platform_key").distinct().collect()} == {"amazon", "noon"}


def test_same_phone_on_both_stores_shares_product_key(spark):
    fact = build_fact_price(add_keys(silver_sample(spark)), "run1")
    n_products = fact.select("product_key").distinct().count()
    n_listings = fact.select("listing_key").distinct().count()
    assert n_listings == 6 and n_products == 4   # iPhone128 + S24 256 are on both stores, plus 2 single-store phones


def test_keys_are_deterministic(spark):
    a = build_fact_price(add_keys(silver_sample(spark)), "run1").select("listing_key", "product_key").collect()
    b = build_fact_price(add_keys(silver_sample(spark)), "run2").select("listing_key", "product_key").collect()
    assert sorted(a) == sorted(b)


# =====================================================================
# Gold quality checks: one passing and one failing input each
# =====================================================================
from pyspark.sql import functions as F  # noqa: E402

from spark_jobs import gold_checks as gc  # noqa: E402
from spark_jobs.gold_checks import MAX_PRICE, MIN_PRICE  # noqa: E402


def good(spark):
    silver = silver_sample(spark)
    keyed = add_keys(silver)
    return silver, keyed, build_fact_price(keyed, "run1")


def test_check_row_count_pass_and_fail(spark):
    silver, _, fact = good(spark)
    assert gc.check_row_count_matches_silver(fact, silver)[1] is True
    name, passed, detail = gc.check_row_count_matches_silver(fact.limit(5), silver)
    assert passed is False and "2026-11-19" in detail


def test_check_unique_grain_pass_and_fail(spark):
    _, _, fact = good(spark)
    assert gc.check_unique_grain(fact)[1] is True
    name, passed, detail = gc.check_unique_grain(fact.unionByName(fact.limit(1)))
    assert passed is False and detail.startswith("1 ")


def test_check_no_empty_keys_pass_and_fail(spark):
    _, _, fact = good(spark)
    assert gc.check_no_empty_keys(fact)[1] is True
    for col in ("product_key", "listing_key", "platform_key"):
        assert gc.check_no_empty_keys(fact.withColumn(col, F.lit("")))[1] is False
    assert gc.check_no_empty_keys(fact.withColumn("date_key", F.lit(None).cast("int")))[1] is False


def test_check_known_platform_pass_and_fail(spark):
    _, _, fact = good(spark)
    dim = build_dim_platform(spark)
    assert gc.check_known_platform(fact, dim)[1] is True
    assert gc.check_known_platform(fact.withColumn("platform_key", F.lit("walmart")), dim)[1] is False


def test_check_known_date_pass_and_fail(spark):
    _, _, fact = good(spark)
    dim = build_dim_date(spark)
    assert gc.check_known_date(fact, dim)[1] is True
    assert gc.check_known_date(fact.withColumn("date_key", F.lit(20300101)), dim)[1] is False


def test_check_valid_price_pass_and_fail(spark):
    _, _, fact = good(spark)
    assert gc.check_valid_price(fact)[1] is True
    for bad in (0, -5, MIN_PRICE - 1, MAX_PRICE + 1):
        assert gc.check_valid_price(fact.withColumn("price", F.lit(bad).cast("decimal(12,2)")))[1] is False, bad
    assert gc.check_valid_price(fact.withColumn("price", F.lit(None).cast("decimal(12,2)")))[1] is False


def test_check_products_have_listings_pass_fail_and_skip(spark):
    _, keyed, fact = good(spark)
    products = keyed.select("product_key").distinct()
    listings = keyed.select("listing_key").distinct()
    assert gc.check_products_have_listings(fact, products, listings)[1] is True
    first_product = products.limit(1).collect()[0]["product_key"]
    assert gc.check_products_have_listings(fact, products.filter(F.col("product_key") != first_product), listings)[1] is False
    first_listing = listings.limit(1).collect()[0]["listing_key"]
    assert gc.check_products_have_listings(fact, products, listings.filter(F.col("listing_key") != first_listing))[1] is False
    name, passed, detail = gc.check_products_have_listings(fact, None, None)
    assert passed is True and detail.startswith(gc.SKIPPED)


def test_run_all_checks_returns_name_passed_detail(spark):
    silver, _, fact = good(spark)
    results = gc.run_all_checks(fact, silver, build_dim_platform(spark), build_dim_date(spark))
    assert len(results) == 7 and gc.all_passed(results)
    assert all(len(r) == 3 and isinstance(r[0], str) and isinstance(r[2], str) for r in results)


# =====================================================================
# Job flow + writer (local Parquet mode): exit codes, nothing written on failure, idempotency
# =====================================================================
from spark_jobs.silver_to_gold import parse_args, process  # noqa: E402


def two_days(spark):
    d2 = date(2026, 11, 20)
    extra = [("amazon", "mobiles", "A1", "Apple", "iPhone 15", 128, "new", Decimal("45500.00"), "EGP", 4.5, "in_stock", d2),
             ("noon", "mobiles", "N1", "Apple", "iPhone 15", 128, "new", Decimal("44000.00"), "EGP", 4.6, "in_stock", d2)]
    return silver_sample(spark).unionByName(spark.createDataFrame(extra, SILVER_SCHEMA))


def read_fact(spark, folder):
    return spark.read.parquet(f"{folder}/fact_price")


def stable_rows(df):
    return sorted(tuple(str(v) for v in r) for r in
                  df.select("dt", "listing_key", "product_key", "platform_key", "price", "rating").collect())


def test_good_input_exits_0_and_writes_everything(spark, tmp_path):
    code = process(spark, two_days(spark), run_id="r1", local_output=str(tmp_path))
    assert code == 0
    assert read_fact(spark, tmp_path).count() == 8
    assert spark.read.parquet(f"{tmp_path}/dim_date").count() == 730
    assert spark.read.parquet(f"{tmp_path}/dim_platform").count() == 2


def test_broken_input_exits_1_and_writes_nothing(spark, tmp_path):
    broken = silver_sample(spark).withColumn("price", F.when(F.col("source_product_id") == "A1", F.lit(500).cast("decimal(12,2)"))
                                             .otherwise(F.col("price")))
    code = process(spark, broken, run_id="r1", local_output=str(tmp_path))
    assert code == 1
    assert not any(tmp_path.iterdir())


def test_dry_run_writes_nothing(spark, tmp_path):
    assert process(spark, silver_sample(spark), run_id="r1", dry_run=True, local_output=str(tmp_path)) == 0
    assert not any(tmp_path.iterdir())


def test_running_the_same_day_twice_is_idempotent(spark, tmp_path):
    silver = silver_sample(spark)
    process(spark, silver, run_id="r1", local_output=str(tmp_path))
    first = stable_rows(read_fact(spark, tmp_path))
    process(spark, silver, run_id="r2", local_output=str(tmp_path))
    second = stable_rows(read_fact(spark, tmp_path))
    assert first == second and len(second) == 6


def test_rerunning_one_day_replaces_only_that_day(spark, tmp_path):
    process(spark, two_days(spark), run_id="r1", local_output=str(tmp_path))
    day1 = silver_sample(spark).withColumn("price", F.col("price") + 1)       # day 2026-11-19 re-scraped, prices +1
    process(spark, day1, run_id="r2", local_output=str(tmp_path))
    fact = read_fact(spark, tmp_path)
    assert fact.count() == 8
    a1 = fact.filter("dt = DATE'2026-11-19' AND platform_key = 'amazon'").agg({"price": "max"}).collect()[0][0]
    assert a1 == Decimal("52001.00")
    assert fact.filter("dt = DATE'2026-11-20'").count() == 2                  # the other day untouched
    assert {r[0] for r in fact.select("gold_run_id").distinct().collect()} == {"r1", "r2"}


def test_a_day_with_no_rows_left_is_removed_from_local_output(spark, tmp_path):
    from spark_jobs.gold_writer import write_gold

    silver = two_days(spark)
    fact = build_fact_price(add_keys(silver), "r1")
    dim_date, dim_platform = build_dim_date(spark), build_dim_platform(spark)
    write_gold(spark, fact, dim_date, dim_platform, ["2026-11-19", "2026-11-20"], local_output=str(tmp_path))

    # the second run says 2026-11-20 belongs to it, but every row of that day is gone
    day1 = fact.filter("dt = DATE'2026-11-19'")
    write_gold(spark, day1, dim_date, dim_platform, ["2026-11-19", "2026-11-20"], local_output=str(tmp_path))

    out = read_fact(spark, tmp_path)
    assert out.filter("dt = DATE'2026-11-20'").count() == 0
    assert out.count() == 6


def test_null_dt_exits_1_without_crashing(spark, tmp_path):
    silver = silver_sample(spark).withColumn("dt", F.lit(None).cast("date"))
    assert process(spark, silver, run_id="r1", local_output=str(tmp_path)) == 1
    assert not any(tmp_path.iterdir())


def test_dim_date_grows_for_days_outside_the_contract_range(spark, tmp_path):
    extra_day = date(2028, 1, 2)
    extra = [("amazon", "mobiles", "A1", "Apple", "iPhone 15", 128, "new", Decimal("45000.00"), "EGP", 4.5,
              "in_stock", extra_day)]
    silver = silver_sample(spark).unionByName(spark.createDataFrame(extra, SILVER_SCHEMA))

    assert process(spark, silver, run_id="r1", local_output=str(tmp_path)) == 0
    dim = spark.read.parquet(f"{tmp_path}/dim_date")
    assert dim.agg({"date": "max"}).collect()[0][0] == date(2028, 12, 31)


def test_parse_args_options():
    a = parse_args(["--all", "--dry-run", "--category", "mobiles"])
    assert a.all and a.dry_run and a.category == "mobiles" and not a.with_dims
    assert parse_args(["--date", "2026-11-19"]).date == "2026-11-19"