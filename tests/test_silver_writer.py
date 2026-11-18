"""
Tests for spark_jobs/silver_writer.py using the local Parquet mode
(the Iceberg mode is checked on the cluster: iceberg.silver.* in Trino).

    RUN_SPARK_TESTS=1 python -m pytest tests/test_silver_writer.py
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

from spark_jobs.silver_writer import build_run_log, write_silver  # noqa: E402


@pytest.fixture(scope="module")
def spark():
    s = SparkSession.builder.master("local[1]").config("spark.sql.session.timeZone", "UTC").getOrCreate()
    yield s
    s.stop()


def frames(spark):
    valid = spark.createDataFrame([("noon", "2026-11-18", 100.0)], "source string, dt string, price double")
    quarantine = spark.createDataFrame([("amazon", "2026-11-18", "missing_storage")],
                                       "source string, dt string, quarantine_reason string")
    return valid, quarantine


def test_run_log_row(spark):
    counts = {"bronze": 10, "cleaned": 8, "valid": 6, "quarantine": 2}
    row = build_run_log("r1", "mobiles", ["2026-11-17", "2026-11-18"], counts, "ok", 0.2, spark).collect()[0]
    assert row["quarantine_rate"] == 0.25 and row["days"] == 2
    assert str(row["first_day"]) == "2026-11-17" and str(row["last_day"]) == "2026-11-18"


def test_ok_run_writes_everything(spark, tmp_path):
    valid, quarantine = frames(spark)
    log = build_run_log("r1", "mobiles", ["2026-11-18"], {"bronze": 2, "cleaned": 2, "valid": 1, "quarantine": 1},
                        "ok", 0.6, spark)
    written = write_silver(spark, valid, quarantine, log, ["2026-11-18"], write_products=True,
                           local_output=str(tmp_path))
    assert set(written) == {"products", "quarantine", "run_log"}
    assert spark.read.parquet(written["products"]).count() == 1


def test_failed_quality_keeps_products_out(spark, tmp_path):
    valid, quarantine = frames(spark)
    log = build_run_log("r2", "mobiles", ["2026-11-18"], {"bronze": 2, "cleaned": 2, "valid": 1, "quarantine": 1},
                        "failed_quality", 0.1, spark)
    written = write_silver(spark, valid, quarantine, log, ["2026-11-18"], write_products=False,
                           local_output=str(tmp_path))
    assert "products" not in written
    assert not (tmp_path / "products").exists()
    assert spark.read.parquet(written["quarantine"]).count() == 1
