import uuid
from datetime import date, datetime, timezone

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.utils import AnalysisException

NAMESPACE = "silver"
PRODUCTS = "products"
QUARANTINE = "quarantine"
RUN_LOG = "run_log"

PARTITIONS = {PRODUCTS: ["dt", "source"], QUARANTINE: ["dt"], RUN_LOG: []}


def _table_exists(spark: SparkSession, name: str) -> bool:
    try:
        spark.table(name).limit(0).collect()
        return True
    except AnalysisException:
        return False


def _replace_days_iceberg(spark: SparkSession, df: DataFrame, table: str, days: list, partition_cols: list,
                          sources: list = None, category: str = None):
    """Create the table on first use; afterwards atomically replace the given days: only this category's rows
    (a laptops run must not delete the phones of the same day), and only the given stores' rows when `sources`
    is set."""
    if not _table_exists(spark, table):
        writer = df.writeTo(table).tableProperty("format-version", "2")
        if partition_cols:
            writer = writer.partitionedBy(*[F.col(c) for c in partition_cols])
        writer.create()
        return
    # one atomic commit: delete rows of these days, insert the new ones
    condition = F.col("dt").isin(*[F.lit(d).cast("date") for d in days])
    if category:
        condition = condition & (F.col("category") == category)
    if sources:
        condition = condition & F.col("source").isin(*sources)
    df.writeTo(table).overwrite(condition)


def build_run_log(run_id: str, category: str, days: list, counts: dict, status: str, max_rate: float,
                  spark: SparkSession) -> DataFrame:
    cleaned = counts["cleaned"]
    rate = (counts["quarantine"] / cleaned) if cleaned else 0.0
    row = [(run_id, datetime.now(timezone.utc).replace(tzinfo=None), category,
            date.fromisoformat(min(days)) if days else None,
            date.fromisoformat(max(days)) if days else None, len(days),
            counts["bronze"], cleaned, counts["valid"], counts["quarantine"],
            round(rate, 4), max_rate, status)]
    schema = ("run_id string, run_at timestamp, category string, first_day date, last_day date, days int, "
              "bronze_rows long, cleaned_rows long, valid_rows long, quarantine_rows long, "
              "quarantine_rate double, max_quarantine_rate double, status string")
    return spark.createDataFrame(row, schema)


def write_silver(spark: SparkSession, valid: DataFrame, quarantine: DataFrame, run_log: DataFrame,
                 days: list, write_products: bool, catalog: str = None, local_output: str = None,
                 sources: list = None, category: str = None):
    """Write quarantine and run log always; products only when write_products is True
    (and then only the rows of `sources`, replacing just those stores' rows of these days).
    Returns {name: location} of what was actually written."""
    if local_output:   # parquet folders, for local tests
        base = local_output.rstrip("/")
        if write_products:
            valid.write.mode("overwrite").partitionBy(*PARTITIONS[PRODUCTS]).parquet(f"{base}/{PRODUCTS}")
        quarantine.write.mode("overwrite").partitionBy(*PARTITIONS[QUARANTINE]).parquet(f"{base}/{QUARANTINE}")
        run_log.write.mode("append").parquet(f"{base}/{RUN_LOG}")
        written = [QUARANTINE, RUN_LOG] + ([PRODUCTS] if write_products else [])
        return {name: f"{base}/{name}" for name in written}

    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {catalog}.{NAMESPACE}")
    names = {name: f"{catalog}.{NAMESPACE}.{name}" for name in (PRODUCTS, QUARANTINE, RUN_LOG)}

    if write_products:
        _replace_days_iceberg(spark, valid, names[PRODUCTS], days, PARTITIONS[PRODUCTS], sources, category)
    _replace_days_iceberg(spark, quarantine, names[QUARANTINE], days, PARTITIONS[QUARANTINE], category=category)

    if _table_exists(spark, names[RUN_LOG]):
        run_log.writeTo(names[RUN_LOG]).append()
    else:
        run_log.writeTo(names[RUN_LOG]).tableProperty("format-version", "2").create()
    if not write_products:
        names.pop(PRODUCTS)
    return names


def new_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "_" + uuid.uuid4().hex[:8]
