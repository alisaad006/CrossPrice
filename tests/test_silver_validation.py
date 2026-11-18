"""
Tests for spark_jobs/silver_validation.py - one test per rule.

Off by default (starting Spark on Windows can hang); turn on where Spark works:

    RUN_SPARK_TESTS=1 python -m pytest tests/test_silver_validation.py
"""

import os
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))

if os.getenv("RUN_SPARK_TESTS") != "1":
    pytest.skip("Spark tests are off - set RUN_SPARK_TESTS=1 to run them", allow_module_level=True)

pyspark = pytest.importorskip("pyspark")
from pyspark.sql import SparkSession  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

from spark_jobs.silver_cleaning import clean_bronze  # noqa: E402
from spark_jobs.silver_validation import validate_dataframe  # noqa: E402

GOOD = ("s3a://lake/bronze/noon/mobiles/dt=2026-11-17/a.json", "2026-11-17", "noon",
        "Apple iPhone 17 Pro 256GB Cosmic Orange (eSIM only)", "92,999", "4.5",
        "2026-11-17T09:00:00+00:00", "https://www.noon.com/egypt-en/x/N70211533V/p/", "Only 2 left")
SCHEMA = ("source_file string, dt string, source string, title string, price string, rating string, "
          "scraped_at string, url string, availability string")


@pytest.fixture(scope="module")
def spark():
    s = (SparkSession.builder.master("local[1]")
         .config("spark.sql.session.timeZone", "UTC").getOrCreate())
    yield s
    s.stop()


@pytest.fixture(scope="module")
def good_row(spark):
    df = spark.createDataFrame([GOOD], SCHEMA).withColumn("dt", F.col("dt").cast("date"))
    return clean_bronze(df).cache()


def reasons_for(good_row, **changes):
    """Apply column changes to the good row, validate, return its quarantine reasons ([] = valid)."""
    df = good_row
    for col, value in changes.items():
        df = df.withColumn(col, value)
    valid, quarantine = validate_dataframe(df)
    rows = quarantine.collect()
    assert len(rows) + valid.count() == 1          # nothing is lost
    return rows[0]["quarantine_reasons"] if rows else []


def test_good_row_is_valid(good_row):
    assert reasons_for(good_row) == []


@pytest.mark.parametrize("make_changes,reason", [
    (lambda: {"title": F.lit(None).cast("string")}, "missing_title"),
    (lambda: {"url": F.lit(" ")}, "missing_url"),
    (lambda: {"url": F.lit("noon.com/x")}, "invalid_url"),
    (lambda: {"source": F.lit("jumia")}, "invalid_source"),
    (lambda: {"source_product_id": F.lit(None).cast("string")}, "missing_product_id"),
    (lambda: {"price": F.lit(None).cast("decimal(12,2)")}, "missing_price"),
    (lambda: {"price": F.lit(-5).cast("decimal(12,2)")}, "price_out_of_range"),
    (lambda: {"price": F.lit(250).cast("decimal(12,2)")}, "price_out_of_range"),        # accessory price
    (lambda: {"price": F.lit(9_999_999).cast("decimal(12,2)")}, "price_out_of_range"),
    (lambda: {"currency": F.lit("USD")}, "invalid_currency"),
    (lambda: {"scraped_at": F.lit(None).cast("timestamp")}, "missing_scraped_at"),
    (lambda: {"scraped_at": F.current_timestamp() + F.expr("INTERVAL 3 DAYS")}, "scraped_at_in_future"),
    (lambda: {"rating": F.lit(9.0)}, "invalid_rating"),
    (lambda: {"brand": F.lit(None).cast("string")}, "missing_brand"),
    (lambda: {"model": F.lit("")}, "missing_model"),
    (lambda: {"storage": F.lit(None).cast("string")}, "missing_storage"),
])
def test_each_error_rule(good_row, make_changes, reason):
    # Spark columns can only be built once Spark is running, hence the lambdas
    assert reason in reasons_for(good_row, **make_changes())


def test_all_reasons_are_reported_not_just_the_first(good_row):
    reasons = reasons_for(good_row, price=F.lit(None).cast("decimal(12,2)"), storage=F.lit(None).cast("string"))
    assert set(reasons) == {"missing_price", "missing_storage"}


def test_warnings_keep_the_row_and_add_flags(good_row):
    df = (good_row.withColumn("color", F.lit(None).cast("string"))
                  .withColumn("rating", F.lit(None).cast("double"))
                  .withColumn("stock_status", F.lit("unknown")))
    valid, quarantine = validate_dataframe(df)
    assert quarantine.count() == 0
    flags = valid.collect()[0]["quality_flags"]
    assert {"missing_color", "missing_rating", "unknown_stock"} <= set(flags)


def test_quarantine_columns(good_row):
    _, quarantine = validate_dataframe(good_row.withColumn("storage", F.lit(None).cast("string")))
    row = quarantine.collect()[0]
    assert row["quarantine_reason"] == "missing_storage"
    assert row["quarantined_at"] is not None
    assert row["price_raw"] == "92,999"            # original values kept for debugging
