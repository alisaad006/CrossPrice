r"""
Matching report: how many phones are matched across Amazon.eg and Noon, and why the rest are not.
Reads silver.products, writes nothing (except CSVs with --csv-dir).

    .\scripts\run_spark_job.ps1 spark_jobs/matching_report.py                    (latest day in Silver)
    .\scripts\run_spark_job.ps1 spark_jobs/matching_report.py --date 2026-11-19
    .\scripts\run_spark_job.ps1 spark_jobs/matching_report.py --all

Sections:
  1. per store: listings and distinct products
  2. matched products (on both stores) with each store's lowest price
  3. products on one store only
  4. near misses: one-store products whose model + storage IS on the other store,
     but with another condition (e.g. New vs Refurbished) - correct to keep apart, shown to check
  5. model names the matching rule rewrote (raw Silver value -> canonical)
"""

import argparse

from pyspark.sql import functions as F

from spark_jobs.gold_dims import build_dim_product
from spark_jobs.gold_tables import add_keys
from spark_jobs.spark_session import ICEBERG_CATALOG, get_spark
from transform.product_matching import canonical_model_col


def parse_args(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--date", default=None, help="YYYY-MM-DD (default: the latest day in Silver)")
    p.add_argument("--all", action="store_true", help="every day (a product counts as matched if both stores ever sold it)")
    p.add_argument("--category", default="mobiles")
    p.add_argument("--silver-path", default=None, help="read Silver Parquet from here instead of Iceberg")
    p.add_argument("--csv-dir", default=None, help="also write matched.csv / one_store.csv folders here")
    return p.parse_args(argv)


def load(spark, args):
    df = spark.read.parquet(args.silver_path) if args.silver_path else spark.table(f"{ICEBERG_CATALOG}.silver.products")
    df = df.filter(F.col("category") == args.category)
    if args.all:
        return df, "all days"
    day = args.date or df.agg(F.max("dt")).collect()[0][0].isoformat()
    return df.filter(F.col("dt") == F.lit(day).cast("date")), day


def build_report(keyed):
    """(products, per_product) DataFrames used by every section - kept separate for tests."""
    products = build_dim_product(keyed.withColumn("dt", F.col("dt").cast("date")))
    per_product = (keyed.groupBy("product_key")
                   .agg(F.min(F.when(F.col("platform_key") == "amazon", F.col("price"))).alias("amazon_price"),
                        F.min(F.when(F.col("platform_key") == "noon", F.col("price"))).alias("noon_price"),
                        F.countDistinct("platform_key").alias("stores"),
                        F.count("*").alias("listings"))
                   .join(products.select("product_key", "model", "storage", "storage_gb", "condition"), "product_key"))
    return products, per_product


def main():
    args = parse_args()
    spark = get_spark("crossprice-matching-report")
    silver, label = load(spark, args)
    keyed = add_keys(silver).cache()
    _, per_product = build_report(keyed)
    per_product = per_product.cache()
    cols = ["model", "storage", "condition"]

    print(f"\n=== 1. per store ({label}) ===")
    (keyed.groupBy("platform_key")
          .agg(F.count("*").alias("listings"), F.countDistinct("product_key").alias("products"))
          .orderBy("platform_key").show())

    total = per_product.count()
    matched = per_product.filter("stores = 2")
    n_matched = matched.count()
    print(f"=== 2. matched on both stores: {n_matched} of {total} products ===")
    (matched.withColumn("saving", F.abs(F.col("amazon_price") - F.col("noon_price")))
            .withColumn("cheaper", F.when(F.col("amazon_price") <= F.col("noon_price"), "amazon").otherwise("noon"))
            .select(*cols, "amazon_price", "noon_price", "cheaper", "saving")
            .orderBy(F.desc("saving")).show(200, truncate=False))

    one = per_product.filter("stores = 1").withColumn(
        "only_on", F.when(F.col("amazon_price").isNotNull(), "amazon").otherwise("noon"))
    print("=== 3. on one store only ===")
    one.groupBy("only_on").count().orderBy("only_on").show()
    one.select("only_on", *cols, F.coalesce("amazon_price", "noon_price").alias("price")) \
       .orderBy("only_on", "model", "storage_gb").show(300, truncate=False)

    print("=== 4. near misses: same model + storage on the other store, other condition ===")
    # what each store sells: (store, model, storage, condition)
    sold = (keyed.select("platform_key", "product_key").distinct()
                 .join(per_product.select("product_key", F.col("model").alias("m"), F.col("storage_gb").alias("s"),
                                          F.col("condition").alias("other_condition")), "product_key")
                 .select(F.col("platform_key").alias("other_store"), "m", "s", "other_condition"))
    near = (one.join(sold, (one.model == sold.m) & (one.storage_gb == sold.s) & (one.only_on != sold.other_store)
                     & (one.condition != sold.other_condition))
               .select("only_on", *cols, "other_store", "other_condition").distinct())
    if near.rdd.isEmpty():
        print("none")
    else:
        near.orderBy("model", "storage").show(100, truncate=False)

    print("=== 5. model names rewritten by the matching rule ===")
    renamed = (keyed.select(F.col("model").alias("silver_model"), canonical_model_col("model").alias("canonical"))
                    .filter(F.col("silver_model") != F.col("canonical")).groupBy("silver_model", "canonical").count())
    if renamed.rdd.isEmpty():
        print("none - Silver model names were already canonical")
    else:
        renamed.orderBy(F.desc("count")).show(100, truncate=False)

    print(f"[MATCHING] {label}: {n_matched} of {total} products are on both stores "
          f"({(n_matched / total * 100 if total else 0):.0f}%)")

    if args.csv_dir:
        base = args.csv_dir.rstrip("/")
        matched.select(*cols, "amazon_price", "noon_price").coalesce(1).write.mode("overwrite") \
               .option("header", True).csv(f"{base}/matched")
        one.select("only_on", *cols, "amazon_price", "noon_price").coalesce(1).write.mode("overwrite") \
           .option("header", True).csv(f"{base}/one_store")
        print(f"[MATCHING] CSV written under {base}/")
    spark.stop()


if __name__ == "__main__":
    main()
