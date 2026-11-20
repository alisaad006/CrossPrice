"""Gold tables: pure DataFrame builders (no reading, no writing, no checks).

    build_dim_date(spark)      one row per calendar day, 2026-01-01 .. 2027-12-31
    build_dim_platform(spark)  one row per store (amazon, noon)
    add_keys(df)               Silver rows -> + product_key, listing_key, platform_key, date_key
    build_fact_price(df, ...)  keyed rows -> fact_price columns

Keys come from transform/product_matching.py (Ali). Until it defines product_key/listing_key,
the stub below is used, so the job runs end to end. Same input -> same key on every run
(no sequences, no ids). A broken matching module is an error, never a silent fallback.
"""

import importlib.util
from datetime import date

from pyspark.sql import Column, DataFrame, SparkSession
from pyspark.sql import functions as F

DATE_START = date(2026, 1, 1)
DATE_END = date(2027, 12, 31)

PLATFORMS = [
    ("amazon", "Amazon.eg", "https://www.amazon.eg", "EG", "EGP"),
    ("noon", "Noon", "https://www.noon.com/egypt-en/", "EG", "EGP"),
]

FACT_COLUMNS = ["date_key", "dt", "listing_key", "product_key", "platform_key",
                "price", "currency", "rating", "stock_status", "gold_run_id", "loaded_at"]


# ---------------------------------------------------------------- keys
# Where the real key functions are expected (first one wins). product_matching.py is the
# name used in the README/transform package; matching.py is kept for older branches.
KEY_MODULES = ("transform.product_matching", "transform.matching")


def _hash_key(*cols) -> Column:
    return F.substring(F.sha2(F.concat_ws("|", *cols), 256), 1, 16)


def _stub_product_key(df=None) -> Column:
    """category | brand | model | storage_gb | condition (see docs/data_contract.md)."""
    return _hash_key(F.lower("category"), F.lower(F.trim("brand")), F.lower(F.trim("model")),
                     F.col("storage_gb").cast("string"), F.lower("condition"))


def _stub_listing_key(df=None) -> Column:
    return _hash_key("source", "source_product_id")


def _load_key_functions():
    """Return (product_key, listing_key): the real implementation when it is ready, else the stub.

    - module missing           -> try the next name, then the stub
    - module present but empty -> still the placeholder, print a line and use the stub
    - module present, one of the two functions missing -> ImportError (a half-done module is a bug)
    - syntax error / error on import -> raised as-is, never hidden
    """
    for name in KEY_MODULES:
        try:
            spec = importlib.util.find_spec(name)
        except ModuleNotFoundError:      # parent package does not exist
            continue
        if spec is None:
            continue
        module = importlib.import_module(name)
        found = {fn: getattr(module, fn, None) for fn in ("product_key", "listing_key")}
        missing = [fn for fn, value in found.items() if not callable(value)]
        if not missing:
            return found["product_key"], found["listing_key"]
        if len(missing) == 2:
            print(f"[gold_tables] {name} is still an empty placeholder - using the stub keys")
            continue
        raise ImportError(f"{name} exists but does not define {', '.join(missing)}")
    return _stub_product_key, _stub_listing_key


product_key, listing_key = _load_key_functions()


def add_keys(df: DataFrame) -> DataFrame:
    """Silver rows + the four key columns Gold needs."""
    return (df.withColumn("product_key", product_key(df))
              .withColumn("listing_key", listing_key(df))
              .withColumn("platform_key", F.col("source"))
              .withColumn("date_key", F.date_format("dt", "yyyyMMdd").cast("int")))


# ---------------------------------------------------------------- dimensions
def build_dim_date(spark: SparkSession, start: date = DATE_START, end: date = DATE_END) -> DataFrame:
    """One row per day. day_of_week: 1 = Monday .. 7 = Sunday. Weekend in Egypt = Friday + Saturday."""
    days = spark.sql(f"SELECT explode(sequence(DATE'{start}', DATE'{end}', INTERVAL 1 DAY)) AS date")
    dow = F.weekday("date") + 1          # Spark weekday(): 0 = Monday (dayofweek() would be 1 = Sunday)
    return days.select(
        F.date_format("date", "yyyyMMdd").cast("int").alias("date_key"),
        "date",
        F.year("date").alias("year"),
        F.quarter("date").alias("quarter"),
        F.month("date").alias("month"),
        F.dayofmonth("date").alias("day"),
        F.date_format("date", "MMMM").alias("month_name"),
        dow.cast("int").alias("day_of_week"),
        F.date_format("date", "EEEE").alias("day_name"),
        dow.isin(5, 6).alias("is_weekend"),
    )


def build_dim_platform(spark: SparkSession) -> DataFrame:
    schema = "platform_key string, platform_name string, base_url string, country string, currency string"
    return spark.createDataFrame(PLATFORMS, schema)


# ---------------------------------------------------------------- fact
def build_fact_price(df: DataFrame, gold_run_id: str) -> DataFrame:
    """Keyed Silver rows -> fact_price. Grain: listing_key + dt (one price per listing per day).

    df must already have product_key, listing_key, platform_key and date_key (see add_keys).
    """
    return df.select(
        F.col("date_key").cast("int"),
        F.col("dt").cast("date"),
        "listing_key",
        "product_key",
        "platform_key",
        F.col("price").cast("decimal(12,2)"),
        "currency",
        F.col("rating").cast("double"),
        "stock_status",
        F.lit(gold_run_id).alias("gold_run_id"),
        F.current_timestamp().alias("loaded_at"),    # session time zone is UTC (spark_session.py)
    )