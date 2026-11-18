"""
Tests for spark_jobs/silver_cleaning.py (the Spark side of the cleaning).

Starting Spark needs Java 17 and takes time, and on Windows it can hang, so
these tests are OFF by default. Turn them on where Spark works (Linux, CI,
inside the Spark container):

    RUN_SPARK_TESTS=1 python -m pytest tests/test_silver_cleaning.py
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

from spark_jobs.silver_cleaning import SILVER_COLUMNS, clean, clean_bronze  # noqa: E402

B = "s3a://lake/bronze"
SCHEMA = ("source_file string, dt string, source string, title string, price string, rate string, "
          "rating string, scraped_at string, url string, availability string")


@pytest.fixture(scope="module")
def spark():
    s = (SparkSession.builder.master("local[1]")
         .config("spark.sql.session.timeZone", "UTC").getOrCreate())
    yield s
    s.stop()


def rows(spark, data):
    df = spark.createDataFrame(data, SCHEMA).withColumn("dt", F.col("dt").cast("date"))
    return df


OLD_AMAZON = (f"{B}/amazon/mobiles/dt=2026-10-08/products.json", "2026-10-08", "amazon.eg",
              "Apple iPhone 16e 128GB White", "86999.0", None, "4.6",
              "2026-10-08T22:24:49.328687+03:00", "https://www.amazon.eg/x/dp/B0DGHYDZR9/ref=x", None)
OLD_NOON = (f"{B}/noon/mobiles/dt=2026-10-08/products.json", "2026-10-08", "noon",
            "Apple Refurbished IPhone 16 Pro Max 512GB Desert Titanium", "49,184", "4.6", None,
            "2026-10-08 22:24:38", "https://www.noon.com/egypt-en/x/N53432547A/p/", "Only 2 left")


def test_clean_bronze_types_and_values(spark):
    out = {r["source"]: r for r in clean_bronze(rows(spark, [OLD_AMAZON, OLD_NOON]))
           .withColumn("ts", F.date_format("scraped_at", "yyyy-MM-dd HH:mm:ss")).collect()}
    amz, noon = out["amazon"], out["noon"]

    assert amz["category"] == "mobiles" and amz["source_product_id"] == "B0DGHYDZR9"
    assert amz["model"] == "iPhone 16e" and str(amz["price"]) == "86999.00"
    assert amz["ts"] == "2026-10-08 19:24:49"           # +03:00 -> UTC
    assert amz["url"] == "https://www.amazon.eg/dp/B0DGHYDZR9"

    assert noon["condition"] == "Refurbished" and noon["color"] == "Desert Titanium"
    assert noon["rating"] == 4.6 and noon["stock_status"] == "low_stock"
    assert noon["ts"] == "2026-10-08 22:24:38"          # no timezone = UTC


def test_columns_and_bad_values(spark):
    bad = (f"{B}/noon/mobiles/dt=2026-11-17/p.json", "2026-11-17", "noon", None, "1.2.3", None, "n/a",
           "not a date", "https://www.noon.com/egypt-en/x/N1/p/", None)
    df = clean_bronze(rows(spark, [bad]))
    assert df.columns == SILVER_COLUMNS
    r = df.collect()[0]
    assert r["price"] is None and r["rating"] is None and r["scraped_at"] is None
    assert r["price_raw"] == "1.2.3" and r["scraped_at_raw"] == "not a date"


def test_same_day_duplicates_keep_latest(spark):
    base = (f"{B}/noon/mobiles/dt=2026-11-17/a.json", "2026-11-17", "noon", "Apple iPhone 18 Pro 512GB",
            "141,999", None, "4.5", "2026-11-17T09:00:00+00:00", "https://www.noon.com/egypt-en/x/N7/p/", None)
    later = list(base)
    later[0], later[4], later[7] = f"{B}/noon/mobiles/dt=2026-11-17/b.json", "139,999", "2026-11-17T12:00:00+00:00"
    other_day = list(base)
    other_day[0], other_day[1] = f"{B}/noon/mobiles/dt=2026-11-18/c.json", "2026-11-18"

    out = clean(rows(spark, [base, tuple(later), tuple(other_day)])).orderBy("dt").collect()
    assert len(out) == 2                                  # one per day
    assert str(out[0]["price"]) == "139999.00"            # latest scrape of the 17th kept
