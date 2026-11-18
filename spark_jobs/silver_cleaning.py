from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql.types import (ArrayType, DoubleType, IntegerType, StringType,
                               StructField, StructType)
from pyspark.sql.window import Window

from transform.cleaning import clean_product

# .../<source>/<category>/dt=YYYY-MM-DD/<file>.json
PATH_RE = r"/([^/]+)/([^/]+)/dt=\d{4}-\d{2}-\d{2}/[^/]+$"

# Raw Bronze fields handed to clean_product (old and new names).
RAW_FIELDS = ["title", "price", "currency", "rating", "rate", "availability", "url",
              "image_url", "image", "scraped_at", "source", "source_product_id", "category"]

CLEAN_SCHEMA = StructType([
    StructField("source", StringType()),
    StructField("category", StringType()),
    StructField("source_product_id", StringType()),
    StructField("title", StringType()),
    StructField("brand", StringType()),
    StructField("model", StringType()),
    StructField("storage", StringType()),
    StructField("storage_gb", IntegerType()),
    StructField("color", StringType()),
    StructField("sim_type", StringType()),
    StructField("version", StringType()),
    StructField("condition", StringType()),
    StructField("price", DoubleType()),
    StructField("currency", StringType()),
    StructField("rating", DoubleType()),
    StructField("stock_status", StringType()),
    StructField("url", StringType()),
    StructField("image_url", StringType()),
    StructField("scraped_at", StringType()),
    StructField("quality_flags", ArrayType(StringType())),
    StructField("price_raw", StringType()),
    StructField("availability_raw", StringType()),
    StructField("scraped_at_raw", StringType()),
])

# Final Silver columns, in order.
SILVER_COLUMNS = [
    "source", "category", "source_product_id", "title",
    "brand", "model", "storage", "storage_gb", "color", "sim_type", "version", "condition",
    "price", "currency", "rating", "stock_status", "url", "image_url",
    "scraped_at", "dt", "quality_flags",
    "price_raw", "availability_raw", "scraped_at_raw", "source_file",
]


def _to_text(value):
    return None if value is None else str(value)


@F.udf(CLEAN_SCHEMA)
def _clean_record(row):
    record = row.asDict() if row is not None else {}
    cleaned = clean_product(record)
    for key in ("price_raw", "availability_raw", "scraped_at_raw"):
        cleaned[key] = _to_text(cleaned.get(key))
    return tuple(cleaned.get(field.name) for field in CLEAN_SCHEMA.fields)


def _col_or_null(df: DataFrame, name: str):
    """Old or new files may not have every field."""
    return F.col(name).cast("string") if name in df.columns else F.lit(None).cast("string")


def clean_bronze(df: DataFrame) -> DataFrame:
    """Bronze rows (all text) -> cleaned rows with Silver types. Duplicates are NOT removed here."""
    raw = F.struct(*[_col_or_null(df, name).alias(name) for name in RAW_FIELDS])
    path_source = F.regexp_extract("source_file", PATH_RE, 1)
    path_category = F.regexp_extract("source_file", PATH_RE, 2)

    return (
        df.select("source_file", "dt", _clean_record(raw).alias("c"))
        .select("source_file", "dt", "c.*")
        # the folder path is the source of truth for source and category
        .withColumn("source", F.coalesce(F.nullif(path_source, F.lit("")), F.col("source")))
        .withColumn("category", F.coalesce(F.nullif(path_category, F.lit("")), F.col("category")))
        .withColumn("price", F.col("price").cast("decimal(12,2)"))
        .withColumn("scraped_at", F.try_to_timestamp("scraped_at"))
        .select(*SILVER_COLUMNS)
    )


def drop_duplicates_per_day(df: DataFrame) -> DataFrame:
    """Same product scraped more than once on the same day -> keep the latest scrape."""
    product_key = F.coalesce(F.col("source_product_id"), F.col("url"))
    window = (Window.partitionBy("source", "dt", product_key)
              .orderBy(F.col("scraped_at").desc_nulls_last(), F.col("source_file").desc()))
    return df.withColumn("_rn", F.row_number().over(window)).filter("_rn = 1").drop("_rn")


def clean(df: DataFrame) -> DataFrame:
    """Full Silver cleaning: clean every row, then remove same-day duplicates."""
    return drop_duplicates_per_day(clean_bronze(df))
