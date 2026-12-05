r"""
Bronze -> Silver job (work in progress - built step by step).

Steps: read Bronze -> clean (values, title attributes, same-day duplicates)
       -> validate (valid rows vs quarantine, with every reason)
       -> write Iceberg tables silver.products / silver.quarantine / silver.run_log

Quality gate, per store (spark_jobs/quality_gate.py): a store whose broken listings are above
MAX_QUARANTINE_RATE (default 20%), or whose listings without a price are above MAX_NO_PRICE_RATE
(default 50%), is NOT written to silver.products for these days; the other store still is.
Quarantine + run log are always written. Status: ok / partial / failed_quality. Only
failed_quality (no store passed) exits with code 1, so Airflow marks the task as failed.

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
from spark_jobs.quality_gate import run_gate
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
                   help="per store: above this share of broken listings, its products are not written (default 0.2)")
    p.add_argument("--max-no-price-rate", type=float,
                   default=float(os.getenv("MAX_NO_PRICE_RATE", "0.5")),
                   help="per store: above this share of listings with no price, its products are not written (default 0.5)")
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


def store_counts(cleaned, quarantine) -> dict:
    """{source: {"cleaned": n, "quarantine": n, "no_price": n}} for the quality gate."""
    out = {r["source"]: {"cleaned": r["n"], "quarantine": 0, "no_price": 0}
           for r in cleaned.groupBy("source").agg(F.count("*").alias("n")).collect()}
    for r in (quarantine.groupBy("source")
              .agg(F.count("*").alias("q"),
                   F.sum(F.array_contains("quarantine_reasons", "missing_price").cast("int")).alias("np"))
              .collect()):
        out.setdefault(r["source"], {"cleaned": 0, "quarantine": 0, "no_price": 0})
        out[r["source"]].update(quarantine=r["q"], no_price=r["np"] or 0)
    return out


def main():
    args = parse_args()
    spark = get_spark("crossprice-bronze-to-silver")
    bronze_base = args.bronze_base or f"s3a://{bucket_name()}/bronze"
    date = None if args.all else args.date
    run_id = new_run_id()

    print(f"[SILVER] run={run_id} category={args.category} "
          f"date={'ALL' if date is None else date} from {bronze_base}")
    raw = read_bronze(spark, bronze_base, args.category, date)
    if raw.limit(1).count() == 0:
        # No store uploaded anything for this day (both scrapes failed). Nothing to clean:
        # stop with a clear message instead of crashing; all_stores_ok reports the missing stores.
        print(f"[SILVER] no Bronze rows for category={args.category} date={date or 'ALL'} - nothing to do")
        spark.stop()
        return
    cleaned = clean(raw).cache()
    print_checks(raw, cleaned)

    valid, quarantine = validate_dataframe(cleaned)
    valid, quarantine = valid.cache(), quarantine.cache()
    print_validation(cleaned, valid, quarantine)

    counts = {"bronze": raw.count(), "cleaned": cleaned.count(),
              "valid": valid.count(), "quarantine": quarantine.count()}
    days = sorted(r["d"] for r in cleaned.select(F.date_format("dt", "yyyy-MM-dd").alias("d")).distinct().collect())
    gate = run_gate(store_counts(cleaned, quarantine), args.max_quarantine_rate, args.max_no_price_rate)
    status = gate.status

    print(f"\n=== run summary ===\n  days: {(days[0] + ' .. ' + days[-1]) if days else 'none'} ({len(days)})\n  {counts}")
    print(f"  quality gate per store (broken max {args.max_quarantine_rate:.0%}, "
          f"no price max {args.max_no_price_rate:.0%}):")
    for s in gate.stores:
        print(f"    {s.source:<8} {s.cleaned:>5} listings  broken {s.error_rate:6.1%}  "
              f"no price {s.no_price_rate:6.1%}  -> {'ok' if s.passed else 'NOT written'}")
    print(f"  -> {status}")

    if args.dry_run:
        print("[SILVER] --dry-run: nothing written")
    else:
        run_log = build_run_log(run_id, args.category, days, counts, status, args.max_quarantine_rate, spark)
        written = write_silver(spark, valid.filter(F.col("source").isin(*gate.passed)) if gate.passed else valid,
                               quarantine, run_log, days,
                               write_products=bool(gate.passed), sources=gate.passed if gate.failed else None,
                               category=args.category, catalog=ICEBERG_CATALOG, local_output=args.local_output)
        if gate.failed:
            print(f"[SILVER] too many bad listings from {', '.join(gate.failed)} - their products are NOT written. "
                  f"Check {written['quarantine']}")
        print("[SILVER] written:")
        for name, target in written.items():
            print(f"[SILVER]   {name:<10} -> {target}")

    spark.stop()
    if status == "failed_quality" and not args.dry_run:
        sys.exit(1)


if __name__ == "__main__":
    main()
