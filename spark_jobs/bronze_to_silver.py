r"""
Bronze -> Silver job (work in progress - built step by step).

Steps: read Bronze -> clean (values, title attributes, same-day duplicates)
       -> validate (valid rows vs quarantine, with every reason)
       -> write Iceberg tables silver.products / silver.quarantine / silver.run_log

If too many rows are quarantined (MAX_QUARANTINE_RATE, default 20%), products are
NOT written (bad data stays out of Silver), quarantine + run log ARE written, and
the job exits with code 1 so Airflow marks the task as failed.

Run from the project root on Windows:
    .\scripts\run_spark_job.ps1 spark_jobs/bronze_to_silver.py --date 2026-11-17
    .\scripts\run_spark_job.ps1 spark_jobs/bronze_to_silver.py --all
    .\scripts\run_spark_job.ps1 spark_jobs/bronze_to_silver.py --date 2026-11-18 --dry-run   (no writing)
"""

import argparse
import os
import sys
from datetime import datetime, timezone

from pyspark.sql import functions as F

from spark_jobs.bronze_reader import read_bronze
from spark_jobs.silver_cleaning import clean
from spark_jobs.silver_validation import validate_dataframe
from spark_jobs.silver_writer import build_run_log, new_run_id, write_silver
from spark_jobs.spark_session import ICEBERG_CATALOG, bucket_name, get_spark


def today_cairo() -> str:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Africa/Cairo")).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--date", default=today_cairo(), help="YYYY-MM-DD (default: today, Cairo time)")
    p.add_argument("--all", action="store_true", help="process the full Bronze history")
    p.add_argument("--category", default="mobiles")
    p.add_argument("--bronze-base", default=None, help="override, e.g. a local folder for testing")
    p.add_argument("--dry-run", action="store_true", help="run everything and print checks, write nothing")
    p.add_argument("--local-output", default=None, help="write Parquet folders here instead of Iceberg (tests)")
    p.add_argument("--max-quarantine-rate", type=float,
                   default=float(os.getenv("MAX_QUARANTINE_RATE", "0.2")),
                   help="above this share of quarantined rows, products are not written (default 0.2)")
    return p.parse_args()


def print_checks(raw, df):
    print("\n=== rows: bronze -> cleaned (after removing same-day duplicates) ===")
    (raw.withColumn("source", F.regexp_extract("source_file", r"/([^/]+)/[^/]+/dt=", 1))
        .groupBy("source").agg(F.count("*").alias("bronze"))
        .join(df.groupBy("source").agg(F.count("*").alias("cleaned")), "source")
        .orderBy("source").show())

    print("=== missing values after cleaning (per source) ===")
    cols = ["price", "rating", "scraped_at", "source_product_id", "brand", "model", "storage", "color"]
    (df.groupBy("source")
       .agg(F.count("*").alias("rows"), *[F.sum(F.col(c).isNull().cast("int")).alias(f"no_{c}") for c in cols])
       .orderBy("source").show())

    print("=== prices that exist in Bronze but failed to convert (should be empty) ===")
    (df.filter(F.col("price").isNull() & F.col("price_raw").isNotNull() & (F.trim("price_raw") != ""))
       .select("source", "dt", "price_raw").show(truncate=False))

    print("=== titles where model / storage / color was not found (check these) ===")
    missing = (df.filter(F.col("model").isNull() | F.col("storage").isNull() | F.col("color").isNull())
                 .select("source",
                         F.concat_ws(",", F.when(F.col("model").isNull(), "model"),
                                     F.when(F.col("storage").isNull(), "storage"),
                                     F.when(F.col("color").isNull(), "color")).alias("missing"),
                         "title")
                 .distinct().orderBy("source", "title"))
    missing.show(60, truncate=False)

    print("=== condition / stock status ===")
    df.groupBy("condition").count().orderBy(F.desc("count")).show()
    df.groupBy("source", "stock_status").count().orderBy("source", F.desc("count")).show()

    print("=== sample ===")
    (df.select("source", "dt", "model", "storage", "color", "sim_type", "condition", "price", "rating")
       .orderBy(F.rand(seed=1)).show(10, truncate=22))


def print_validation(cleaned, valid, quarantine):
    print("\n=== validation: cleaned -> valid + quarantine ===")
    (cleaned.groupBy("source").agg(F.count("*").alias("cleaned"))
        .join(valid.groupBy("source").agg(F.count("*").alias("valid")), "source", "left")
        .join(quarantine.groupBy("source").agg(F.count("*").alias("quarantine")), "source", "left")
        .fillna(0).orderBy("source").show())

    print("=== quarantine reasons (a row can have more than one) ===")
    (quarantine.select("source", F.explode("quarantine_reasons").alias("reason"))
        .groupBy("source", "reason").count().orderBy("source", F.desc("count")).show(50, truncate=False))

    print("=== quarantined rows ===")
    (quarantine.select("source", "dt", "price_raw", F.array_join("quarantine_reasons", ",").alias("reasons"), "title")
        .orderBy("source", "dt").show(30, truncate=60))

    print("=== warnings on valid rows (kept in Silver) ===")
    (valid.select("source", F.explode("quality_flags").alias("flag"))
        .groupBy("source", "flag").count().orderBy("source", F.desc("count")).show(truncate=False))


def main():
    args = parse_args()
    spark = get_spark("crossprice-bronze-to-silver")
    bronze_base = args.bronze_base or f"s3a://{bucket_name()}/bronze"
    date = None if args.all else args.date
    run_id = new_run_id()

    print(f"[SILVER] run={run_id} category={args.category} "
          f"date={'ALL' if date is None else date} from {bronze_base}")
    raw = read_bronze(spark, bronze_base, args.category, date)
    cleaned = clean(raw).cache()
    print_checks(raw, cleaned)

    valid, quarantine = validate_dataframe(cleaned)
    valid, quarantine = valid.cache(), quarantine.cache()
    print_validation(cleaned, valid, quarantine)

    counts = {"bronze": raw.count(), "cleaned": cleaned.count(),
              "valid": valid.count(), "quarantine": quarantine.count()}
    days = sorted(r["d"] for r in cleaned.select(F.date_format("dt", "yyyy-MM-dd").alias("d")).distinct().collect())
    rate = counts["quarantine"] / counts["cleaned"] if counts["cleaned"] else 0.0
    status = "ok" if rate <= args.max_quarantine_rate else "failed_quality"

    print(f"\n=== run summary ===\n  days: {days[0]} .. {days[-1]} ({len(days)})\n  {counts}\n"
          f"  quarantine rate: {rate:.1%} (max {args.max_quarantine_rate:.0%}) -> {status}")

    if args.dry_run:
        print("[SILVER] --dry-run: nothing written")
    else:
        run_log = build_run_log(run_id, args.category, days, counts, status, args.max_quarantine_rate, spark)
        written = write_silver(spark, valid, quarantine, run_log, days,
                               write_products=(status == "ok"),
                               catalog=ICEBERG_CATALOG, local_output=args.local_output)
        if status != "ok":
            print(f"[SILVER] quarantine rate too high - products NOT written. Check {written['quarantine']}")
        print("[SILVER] written:")
        for name, target in written.items():
            print(f"[SILVER]   {name:<10} -> {target}")

    spark.stop()
    if status != "ok" and not args.dry_run:
        sys.exit(1)


if __name__ == "__main__":
    main()
