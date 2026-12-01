"""All Gold writes live here.

    fact_price             replace whole days, never append (partitioned by dt)
    dim_date, dim_platform createOrReplace (tiny, always rewritten)
    dim_product/dim_listing are written by Ali's MERGE, not here.

local_output (a folder) writes Parquet instead of Iceberg, for tests.
"""

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.utils import AnalysisException

from spark_jobs.spark_session import ICEBERG_CATALOG

NAMESPACE = "gold"          # phones; other categories get their own namespace (gold_namespace)


def gold_namespace(category: str = "mobiles") -> str:
    """Where a category's Gold lives: phones in "gold" (what the site and the API read), every other
    category in "gold_<category>" (laptops -> gold_laptops), so a new category can never reach the phone site."""
    return NAMESPACE if category in (None, "", "mobiles") else f"gold_{category}"
FACT_PRICE = "fact_price"
DIM_DATE = "dim_date"
DIM_PLATFORM = "dim_platform"


def _table_exists(spark: SparkSession, name: str) -> bool:
    try:
        spark.table(name).limit(0).collect()
        return True
    except AnalysisException:
        return False


def _replace_days_iceberg(spark: SparkSession, df: DataFrame, table: str, days: list, partition_cols: list):
    """Create the table on first use; afterwards atomically replace the given days.
    (Same pattern as silver_writer._replace_days_iceberg.)"""
    if not _table_exists(spark, table):
        writer = df.writeTo(table).tableProperty("format-version", "2")
        if partition_cols:
            writer = writer.partitionedBy(*[F.col(c) for c in partition_cols])
        writer.create()
        return
    # one atomic commit: delete rows of these days, insert the new ones
    df.writeTo(table).overwrite(F.col("dt").isin(*[F.lit(d).cast("date") for d in days]))


def _create_or_replace(df: DataFrame, table: str):
    df.writeTo(table).tableProperty("format-version", "2").createOrReplace()


def _replace_days_parquet(spark: SparkSession, df: DataFrame, path: str, days: list):
    """Parquet has no atomic partition replace, so keep the other days and rewrite the folder.

    Dynamic overwrite alone is not enough: a day whose rows all disappeared from Silver
    would keep its old rows. Dropping the requested days first makes the result identical
    to the Iceberg path.
    """
    try:
        old = spark.read.parquet(path)
    except AnalysisException:            # first run: nothing there yet
        old = None
    if old is not None:
        if days:
            old = old.filter(~F.col("dt").isin(*[F.lit(d).cast("date") for d in days]))
        # overwrite deletes the folder before the job runs, so the old rows must already be
        # materialised - otherwise the scan fails reading files that were just removed
        merged = old.unionByName(df, allowMissingColumns=True).persist()
        try:
            merged.count()
            merged.write.mode("overwrite").partitionBy("dt").parquet(path)
        finally:
            merged.unpersist()
        return
    df.write.mode("overwrite").partitionBy("dt").parquet(path)


def write_gold(spark: SparkSession, fact: DataFrame, dim_date: DataFrame, dim_platform: DataFrame,
               days: list, catalog: str = ICEBERG_CATALOG, local_output: str = None,
               namespace: str = NAMESPACE) -> dict:
    """Write fact_price (days replaced) and the two small dimensions. Returns {name: location}."""
    if local_output:
        base = local_output.rstrip("/")
        _replace_days_parquet(spark, fact, f"{base}/{FACT_PRICE}", days)
        dim_date.write.mode("overwrite").parquet(f"{base}/{DIM_DATE}")
        dim_platform.write.mode("overwrite").parquet(f"{base}/{DIM_PLATFORM}")
        return {n: f"{base}/{n}" for n in (FACT_PRICE, DIM_DATE, DIM_PLATFORM)}

    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {catalog}.{namespace}")
    names = {n: f"{catalog}.{namespace}.{n}" for n in (FACT_PRICE, DIM_DATE, DIM_PLATFORM)}
    _create_or_replace(dim_date, names[DIM_DATE])
    _create_or_replace(dim_platform, names[DIM_PLATFORM])
    _replace_days_iceberg(spark, fact, names[FACT_PRICE], days, ["dt"])
    return names