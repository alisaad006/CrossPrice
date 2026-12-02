"""Silver quality gate, per store (spark_jobs/quality_gate.py). Test3 #4: one store's bad day was hidden
by the other store's good day, because the rate was counted over both stores together."""
import os
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))

from spark_jobs.quality_gate import check_store, run_gate  # noqa: E402

MAX, MAX_NO_PRICE = 0.2, 0.5


def test_bad_store_is_not_hidden_by_the_good_one():
    # 50 of 200 Amazon listings broken (25%), Noon clean: together only 4.4%, but Amazon must not pass
    gate = run_gate({"amazon": {"cleaned": 200, "quarantine": 50, "no_price": 0},
                     "noon": {"cleaned": 1120, "quarantine": 9, "no_price": 0}}, MAX, MAX_NO_PRICE)
    assert gate.status == "partial"
    assert gate.passed == ["noon"] and gate.failed == ["amazon"]


def test_listings_without_a_price_are_not_broken_data():
    # the real 27 Nov Amazon day: 201 listings, 65 set aside, 58 of them simply had no price (not for sale)
    s = check_store("amazon", 201, 65, 58, MAX, MAX_NO_PRICE)
    assert s.error_rate == round(7 / 143, 4) and s.no_price_rate == round(58 / 201, 4)
    assert s.passed


def test_most_cards_without_a_price_means_the_scraper_broke():
    s = check_store("amazon", 200, 150, 140, MAX, MAX_NO_PRICE)
    assert not s.passed and s.no_price_rate == 0.7


def test_status_values():
    good = {"cleaned": 100, "quarantine": 1, "no_price": 0}
    bad = {"cleaned": 100, "quarantine": 50, "no_price": 0}
    assert run_gate({"amazon": good, "noon": good}, MAX, MAX_NO_PRICE).status == "ok"
    assert run_gate({"amazon": bad, "noon": good}, MAX, MAX_NO_PRICE).status == "partial"
    assert run_gate({"amazon": bad, "noon": bad}, MAX, MAX_NO_PRICE).status == "failed_quality"
    assert run_gate({}, MAX, MAX_NO_PRICE).status == "failed_quality"


def test_store_with_only_quarantined_rows_fails():
    assert not check_store("amazon", 5, 5, 5, MAX, MAX_NO_PRICE).passed


@pytest.mark.skipif(os.getenv("RUN_SPARK_TESTS") != "1", reason="Spark tests are off - set RUN_SPARK_TESTS=1")
def test_store_counts_from_the_silver_frames():
    pytest.importorskip("pyspark")
    from pyspark.sql import SparkSession
    from spark_jobs.bronze_to_silver import store_counts
    spark = SparkSession.builder.master("local[1]").getOrCreate()
    cleaned = spark.createDataFrame([("amazon",)] * 4 + [("noon",)] * 3, "source string")
    quarantine = spark.createDataFrame(
        [("amazon", ["missing_price"]), ("amazon", ["missing_price", "missing_model"]), ("amazon", ["missing_storage"])],
        "source string, quarantine_reasons array<string>")
    assert store_counts(cleaned, quarantine) == {
        "amazon": {"cleaned": 4, "quarantine": 3, "no_price": 2},
        "noon": {"cleaned": 3, "quarantine": 0, "no_price": 0}}


def test_a_missing_store_makes_the_run_partial():
    good = {"cleaned": 1000, "quarantine": 10, "no_price": 0}
    gate = run_gate({"noon": good}, MAX, MAX_NO_PRICE)
    assert gate.status == "partial"
    assert gate.failed == ["amazon"] and gate.passed == ["noon"]
    assert run_gate({}, MAX, MAX_NO_PRICE).status == "failed_quality"
    assert run_gate({"noon": good}, MAX, MAX_NO_PRICE, expected=("noon",)).status == "ok"
