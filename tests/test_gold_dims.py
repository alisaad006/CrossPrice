"""dim_product / dim_listing and the full Gold job with dimensions (local Parquet, no Iceberg needed).

    RUN_SPARK_TESTS=1 python -m pytest tests/test_gold_dims.py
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
from pyspark.sql import functions as F  # noqa: E402

from spark_jobs.gold_dims import (LISTING_ATTRS, build_dim_listing, build_dim_product, merge_rows,  # noqa: E402
                                  write_dims_local)
from spark_jobs.gold_tables import add_keys  # noqa: E402
from spark_jobs.silver_to_gold import process  # noqa: E402
from transform.product_matching import product_key_value  # noqa: E402


@pytest.fixture(scope="module")
def spark():
    s = (SparkSession.builder.master("local[1]").config("spark.sql.session.timeZone", "UTC")
         .config("spark.ui.enabled", "false").getOrCreate())
    yield s
    s.stop()


SCHEMA = ("source string, category string, source_product_id string, brand string, model string, "
          "storage string, storage_gb int, color string, condition string, price decimal(12,2), currency string, "
          "rating double, stock_status string, url string, image_url string, dt date")
D1, D2 = date(2026, 11, 18), date(2026, 11, 19)


def row(source, pid, model, gb, color, condition, price, dt, url=None):
    return (source, "mobiles", pid, "Apple", model, None, gb, color, condition, Decimal(price), "EGP", 4.5,
            "in_stock", url or f"https://{source}.example/{pid}", f"https://img.example/{pid}.jpg", dt)


def silver(spark, rows):
    return spark.createDataFrame(rows, SCHEMA)


def real_day(spark):
    """Shapes from the 19 Nov run: iPhone 17 on both stores in different colors, a Promax spelling,
    one refurbished phone that must not match the new one, one Noon-only phone."""
    return silver(spark, [
        row("amazon", "B0IP17BLK", "iPhone 17", 256, "Black", "New", "69900", D2),
        row("noon", "N17LAV", "iPhone 17", 256, "Lavender", "New", "72000", D2),
        row("amazon", "B0IP17PM", "iPhone 17 Promax", 256, "Cosmic Orange", "New", "99999", D2),
        row("noon", "N17PM", "iPhone 17 Pro Max", 256, "Cosmic Orange", "New", "97756", D2),
        row("noon", "N17PMR", "iPhone 17 Pro Max", 256, "Silver", "Refurbished", "88000", D2),
        row("noon", "N16P", "iPhone 16 Plus", 128, "White", "New", "69999", D2),
    ])


def test_dim_product_one_row_per_phone_across_stores(spark):
    dim = build_dim_product(add_keys(real_day(spark)))
    assert dim.count() == 4                                    # 17, 17 Pro Max new, 17 Pro Max refurb, 16 Plus
    pm = dim.filter("model = 'iPhone 17 Pro Max' AND condition = 'New'").collect()
    assert len(pm) == 1                                        # Promax and Pro Max are one product
    assert pm[0]["storage"] == "256GB" and pm[0]["brand"] == "Apple" and pm[0]["category"] == "mobiles"
    assert pm[0]["product_key"] == product_key_value("mobiles", "Apple", "iPhone 17 Pro Max", 256, "New")


def test_matched_products_are_on_both_stores(spark):
    keyed = add_keys(real_day(spark))
    stores = keyed.groupBy("product_key").agg(F.countDistinct("platform_key").alias("n"))
    assert stores.filter("n = 2").count() == 2                 # iPhone 17 and 17 Pro Max (new)


def test_dim_listing_keeps_store_and_color(spark):
    dim = build_dim_listing(add_keys(real_day(spark)))
    assert dim.count() == 6
    lav = dim.filter("source_product_id = 'N17LAV'").collect()[0]
    assert (lav["platform_key"], lav["color"], lav["first_seen"], lav["last_seen"]) == ("noon", "Lavender", D2, D2)


def test_first_and_last_seen_over_several_days(spark):
    rows = [row("amazon", "B0IP17BLK", "iPhone 17", 256, "Black", "New", "70500", D1, url="https://old"),
            row("amazon", "B0IP17BLK", "iPhone 17", 256, "Black", "New", "69900", D2, url="https://new")]
    keyed = add_keys(silver(spark, rows))
    p = build_dim_product(keyed).collect()[0]
    lst = build_dim_listing(keyed).collect()[0]
    assert (p["first_seen"], p["last_seen"]) == (D1, D2)
    assert (lst["first_seen"], lst["last_seen"], lst["url"]) == (D1, D2, "https://new")   # latest attributes


def test_merge_rule_inserts_updates_and_keeps_history(spark):
    old = build_dim_listing(add_keys(silver(spark, [
        row("amazon", "A1", "iPhone 17", 256, "Black", "New", "70000", D1, url="https://old"),
        row("noon", "N1", "iPhone 17", 256, "Black", "New", "72000", D1)])))
    new = build_dim_listing(add_keys(silver(spark, [
        row("amazon", "A1", "iPhone 17", 256, "Black", "New", "69900", D2, url="https://new"),
        row("amazon", "A2", "iPhone Air", 256, "Gold", "New", "72999", D2)])))
    merged = {r["source_product_id"]: r for r in merge_rows(old, new, "listing_key", LISTING_ATTRS).collect()}
    assert set(merged) == {"A1", "N1", "A2"}                    # N1 kept, A2 inserted
    assert (merged["A1"]["first_seen"], merged["A1"]["last_seen"], merged["A1"]["url"]) == (D1, D2, "https://new")
    assert merged["N1"]["last_seen"] == D1


def test_merging_an_older_day_does_not_overwrite_newer_attributes(spark):
    newer = build_dim_listing(add_keys(silver(spark, [row("amazon", "A1", "iPhone 17", 256, "Black", "New", "1", D2, url="https://new")])))
    older = build_dim_listing(add_keys(silver(spark, [row("amazon", "A1", "iPhone 17", 256, "Black", "New", "1", D1, url="https://old")])))
    r = merge_rows(newer, older, "listing_key", LISTING_ATTRS).collect()[0]
    assert (r["url"], r["first_seen"], r["last_seen"]) == ("https://new", D1, D2)


def test_write_dims_local_twice_is_idempotent(spark, tmp_path):
    keyed = add_keys(real_day(spark))
    write_dims_local(spark, keyed, str(tmp_path))
    first = sorted(map(tuple, spark.read.parquet(f"{tmp_path}/dim_listing").collect()))
    write_dims_local(spark, keyed, str(tmp_path))
    second = sorted(map(tuple, spark.read.parquet(f"{tmp_path}/dim_listing").collect()))
    assert first == second and len(second) == 6


def test_full_job_writes_all_five_tables_and_keys_join(spark, tmp_path):
    two_days = real_day(spark).unionByName(silver(spark, [
        row("amazon", "B0IP17BLK", "iPhone 17", 256, "Black", "New", "70500", D1)]))
    assert process(spark, two_days, run_id="r1", local_output=str(tmp_path)) == 0
    read = lambda n: spark.read.parquet(f"{tmp_path}/{n}")  # noqa: E731
    fact, product, listing = read("fact_price"), read("dim_product"), read("dim_listing")
    assert fact.count() == 7 and product.count() == 4 and listing.count() == 6
    assert read("dim_date").count() == 730 and read("dim_platform").count() == 2
    assert fact.join(product, "product_key", "left_anti").count() == 0
    assert fact.join(listing, "listing_key", "left_anti").count() == 0
    blk = listing.filter("source_product_id = 'B0IP17BLK'").collect()[0]
    assert (blk["first_seen"], blk["last_seen"]) == (D1, D2)


def test_no_dims_flag_writes_only_fact_and_small_dims(spark, tmp_path):
    assert process(spark, real_day(spark), run_id="r1", local_output=str(tmp_path), with_dims=False) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ["dim_date", "dim_platform", "fact_price"]


def test_failed_check_writes_no_dims_either(spark, tmp_path):
    bad = real_day(spark).withColumn("price", F.lit(10).cast("decimal(12,2)"))   # below the Silver bound
    assert process(spark, bad, run_id="r1", local_output=str(tmp_path)) == 1
    assert not any(tmp_path.iterdir())


def _with_image(r, image):
    return r[:-2] + (image, r[-1])


def test_dim_listing_keeps_the_last_real_photo(spark):
    rows = [_with_image(row("noon", "N1", "iPhone 17", 256, "Black", "New", "70000", D1), "https://f.nooncdn.com/p/a.jpg"),
            _with_image(row("noon", "N1", "iPhone 17", 256, "Black", "New", "69000", D2), None)]
    lst = build_dim_listing(add_keys(silver(spark, rows))).collect()[0]
    assert (lst["last_seen"], lst["image_url"]) == (D2, "https://f.nooncdn.com/p/a.jpg")


def test_merge_does_not_blank_a_photo_we_already_had(spark):
    old = build_dim_listing(add_keys(silver(spark, [
        _with_image(row("noon", "N1", "iPhone 17", 256, "Black", "New", "70000", D1), "https://f.nooncdn.com/p/old.jpg")])))
    new = build_dim_listing(add_keys(silver(spark, [
        _with_image(row("noon", "N1", "iPhone 17", 256, "Black", "New", "69000", D2), None)])))
    merged = merge_rows(old, new, "listing_key", LISTING_ATTRS).collect()[0]
    assert (merged["last_seen"], merged["image_url"]) == (D2, "https://f.nooncdn.com/p/old.jpg")
    newer = build_dim_listing(add_keys(silver(spark, [
        _with_image(row("noon", "N1", "iPhone 17", 256, "Black", "New", "68000", D2), "https://f.nooncdn.com/p/new.jpg")])))
    assert merge_rows(old, newer, "listing_key", LISTING_ATTRS).collect()[0]["image_url"] == "https://f.nooncdn.com/p/new.jpg"
