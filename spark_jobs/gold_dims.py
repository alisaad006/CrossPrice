"""dim_product and dim_listing: built from keyed Silver rows, written with MERGE INTO.

    build_dim_product(keyed)   one row per product_key in this batch
    build_dim_listing(keyed)   one row per listing_key in this batch
    merge_rows(old, new, key)  the MERGE rule as plain DataFrames (local runs and tests)
    merge_dim_product(spark, keyed, catalog)   Iceberg MERGE INTO lake.gold.dim_product
    merge_dim_listing(spark, keyed, catalog)   Iceberg MERGE INTO lake.gold.dim_listing
    write_dims_local(spark, keyed, base)       same result as Parquet folders (tests, --local-output)

MERGE rule (both tables), so re-running any day or --all gives the same result:
    new key                -> inserted
    existing key           -> first_seen = earliest, last_seen = latest,
                              attributes (url, image, color, ...) from the most recent day
"""

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F
from pyspark.sql.utils import AnalysisException

from transform.product_matching import canonical_model_col, condition_label_col, storage_label_col

NAMESPACE = "gold"
DIM_PRODUCT = "dim_product"
DIM_LISTING = "dim_listing"

PRODUCT_COLUMNS = ["product_key", "category", "brand", "model", "storage", "storage_gb", "condition",
                   "first_seen", "last_seen"]
LISTING_COLUMNS = ["listing_key", "product_key", "platform_key", "source_product_id", "color", "url",
                   "image_url", "first_seen", "last_seen"]
PRODUCT_ATTRS = [c for c in PRODUCT_COLUMNS if c not in ("product_key", "first_seen", "last_seen")]
LISTING_ATTRS = [c for c in LISTING_COLUMNS if c not in ("listing_key", "first_seen", "last_seen")]


def _latest_per_key(df: DataFrame, key: str, columns: list) -> DataFrame:
    """For each key: attributes from its most recent row, plus first_seen / last_seen over all rows.
    Ties on the same day are broken by the other columns, so the result never depends on row order."""
    order = [F.col("dt").desc()] + [F.col(c).asc_nulls_last() for c in columns if c not in (key, "dt")]
    w = Window.partitionBy(key).orderBy(*order)
    seen = df.groupBy(key).agg(F.min("dt").alias("first_seen"), F.max("dt").alias("last_seen"))
    latest = df.withColumn("_rn", F.row_number().over(w)).filter("_rn = 1").drop("_rn", "dt")
    return latest.join(seen, key)


def build_dim_product(keyed: DataFrame) -> DataFrame:
    rows = keyed.filter(F.col("product_key").isNotNull()).select(
        "product_key",
        F.lower(F.trim("category")).alias("category"),
        F.trim("brand").alias("brand"),
        canonical_model_col("model").alias("model"),
        storage_label_col("storage_gb").alias("storage"),
        F.col("storage_gb").cast("int").alias("storage_gb"),
        condition_label_col("condition").alias("condition"),
        F.col("dt").cast("date").alias("dt"),
    )
    return _latest_per_key(rows, "product_key", PRODUCT_ATTRS).select(*PRODUCT_COLUMNS)


def _optional(df: DataFrame, col: str):
    """Silver always has these; small test frames may not."""
    return F.col(col) if col in df.columns else F.lit(None).cast("string").alias(col)


def build_dim_listing(keyed: DataFrame) -> DataFrame:
    rows = keyed.filter(F.col("listing_key").isNotNull()).select(
        "listing_key", "product_key", "platform_key", "source_product_id",
        _optional(keyed, "color"), _optional(keyed, "url"), _optional(keyed, "image_url"),
        F.col("dt").cast("date").alias("dt"),
    )
    latest = _latest_per_key(rows, "listing_key", LISTING_ATTRS)
    return _keep_last_image(latest, rows, "dt").select(*LISTING_COLUMNS)


def _keep_last_image(latest: DataFrame, rows: DataFrame, order_col: str) -> DataFrame:
    """image_url = the newest non-empty photo of the listing, so one scrape that missed the
    photo (or a cleaned-away placeholder) does not blank a photo we already had."""
    w = Window.partitionBy("listing_key").orderBy(F.col(order_col).desc(), F.col("image_url").asc())
    photo = (rows.filter(F.col("image_url").isNotNull())
             .withColumn("_rn", F.row_number().over(w)).filter("_rn = 1")
             .select("listing_key", F.col("image_url").alias("_photo")))
    return (latest.join(photo, "listing_key", "left")
            .withColumn("image_url", F.coalesce("_photo", "image_url")).drop("_photo"))


def merge_rows(old: DataFrame, new: DataFrame, key: str, attrs: list) -> DataFrame:
    """The MERGE rule on plain DataFrames: what the table looks like after merging `new` into `old`."""
    if old is None:
        return new
    both = old.select(new.columns).unionByName(new)
    w = Window.partitionBy(key).orderBy(F.col("last_seen").desc(), *[F.col(c).asc_nulls_last() for c in attrs])
    latest = both.withColumn("_rn", F.row_number().over(w)).filter("_rn = 1").drop("_rn", "first_seen", "last_seen")
    seen = both.groupBy(key).agg(F.min("first_seen").alias("first_seen"), F.max("last_seen").alias("last_seen"))
    merged = latest.join(seen, key)
    if key == "listing_key" and "image_url" in new.columns:
        merged = _keep_last_image(merged, both, "last_seen")
    return merged.select(new.columns)


# ---------------------------------------------------------------- Iceberg (production)
def _table_exists(spark: SparkSession, name: str) -> bool:
    try:
        spark.table(name).limit(0).collect()
        return True
    except AnalysisException:
        return False


def _materialise(spark: SparkSession, df: DataFrame) -> DataFrame:
    """Cut the plan back to plain rows (dims are small: tens of products, hundreds of listings).

    Spark 4.1 + Iceberg cannot plan a MERGE whose source still reads lake.silver.products through a
    Python UDF ("[INTERNAL_ERROR] ... No plan for TableReference ... lake.silver.products").
    A source made of in-memory rows has no such reference."""
    return spark.createDataFrame(df.collect(), df.schema)


def _merge_iceberg(spark: SparkSession, updates: DataFrame, table: str, key: str, attrs: list):
    updates = _materialise(spark, updates)
    if not _table_exists(spark, table):
        updates.writeTo(table).tableProperty("format-version", "2").create()
        return
    view = f"_{table.split('.')[-1]}_updates"
    updates.createOrReplaceTempView(view)
    newer = "s.last_seen >= t.last_seen"
    set_attrs = ",\n            ".join(f"t.{c} = CASE WHEN {newer} THEN s.{c} ELSE t.{c} END" for c in attrs)
    spark.sql(f"""
        MERGE INTO {table} t
        USING {view} s
        ON t.{key} = s.{key}
        WHEN MATCHED THEN UPDATE SET
            {set_attrs},
            t.first_seen = least(t.first_seen, s.first_seen),
            t.last_seen  = greatest(t.last_seen, s.last_seen)
        WHEN NOT MATCHED THEN INSERT *
    """)


def merge_dim_product(spark: SparkSession, keyed: DataFrame, catalog: str, namespace: str = NAMESPACE):
    _merge_iceberg(spark, build_dim_product(keyed), f"{catalog}.{namespace}.{DIM_PRODUCT}", "product_key", PRODUCT_ATTRS)


def merge_dim_listing(spark: SparkSession, keyed: DataFrame, catalog: str, namespace: str = NAMESPACE):
    _merge_iceberg(spark, build_dim_listing(keyed), f"{catalog}.{namespace}.{DIM_LISTING}", "listing_key", LISTING_ATTRS)


# ---------------------------------------------------------------- Parquet (local runs, tests)
def _read_or_none(spark: SparkSession, path: str):
    try:
        return spark.read.parquet(path)
    except AnalysisException:
        return None


def write_dims_local(spark: SparkSession, keyed: DataFrame, base: str) -> dict:
    """Same MERGE result as Iceberg, written as Parquet under base/dim_product and base/dim_listing."""
    out = {}
    for name, builder, key, attrs in ((DIM_PRODUCT, build_dim_product, "product_key", PRODUCT_ATTRS),
                                      (DIM_LISTING, build_dim_listing, "listing_key", LISTING_ATTRS)):
        path = f"{base.rstrip('/')}/{name}"
        merged = merge_rows(_read_or_none(spark, path), builder(keyed), key, attrs).persist()
        merged.count()   # materialise before overwriting the folder it may have been read from
        merged.write.mode("overwrite").parquet(path)
        merged.unpersist()
        out[name] = path
    return out
