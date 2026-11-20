r"""
Silver -> Gold job: builds the whole Gold star schema for the days asked.

Steps: read silver.products -> add keys -> build dim_date / dim_platform / fact_price
       -> run the quality checks -> (only if every check passes) write.

One failed check = nothing is written and the job exits with code 1.
fact_price is replaced day by day, so running a day twice gives the same result.

Run from the project root on Windows:
    .\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --date 2026-11-19
    .\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --all
    .\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --all --dry-run     (no writing)
    .\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --all --with-dims   (once Ali's gold_dims.py exists)
"""

import argparse
import sys
from datetime import date, datetime, timezone

from pyspark.sql import functions as F

from spark_jobs.gold_checks import all_passed, check_products_have_listings, print_checks, run_all_checks
from spark_jobs.gold_tables import (DATE_END, DATE_START, add_keys, build_dim_date, build_dim_platform,
                                    build_fact_price)
from spark_jobs.gold_writer import write_gold
from spark_jobs.silver_writer import new_run_id
from spark_jobs.spark_session import ICEBERG_CATALOG, get_spark


def today_cairo() -> str:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("Africa/Cairo")).strftime("%Y-%m-%d")
    except Exception:
        return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def parse_args(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--date", default=today_cairo(), help="YYYY-MM-DD (default: today, Cairo time)")
    p.add_argument("--all", action="store_true", help="every day present in silver.products")
    p.add_argument("--category", default="mobiles")
    p.add_argument("--dry-run", action="store_true", help="build everything, run every check, write nothing")
    p.add_argument("--with-dims", action="store_true",
                   help="also MERGE dim_product / dim_listing with Ali's spark_jobs/gold_dims.py")
    p.add_argument("--silver-path", default=None, help="read Silver Parquet from here instead of Iceberg (tests)")
    p.add_argument("--local-output", default=None, help="write Parquet folders here instead of Iceberg (tests)")
    return p.parse_args(argv)


def load_silver(spark, args, catalog: str = ICEBERG_CATALOG):
    df = spark.read.parquet(args.silver_path) if args.silver_path else spark.table(f"{catalog}.silver.products")
    df = df.filter(F.col("category") == args.category)
    if not args.all:
        df = df.filter(F.col("dt") == F.lit(args.date).cast("date"))
    return df


def merge_dimensions(spark, keyed, catalog: str):
    """Step 5: Ali's MERGE INTO for dim_product and dim_listing, then read them back for the checks.

    Assumed interface (agree it with Ali) - spark_jobs/gold_dims.py:
        merge_dim_product(spark, keyed_df, catalog)
        merge_dim_listing(spark, keyed_df, catalog)
    """
    try:
        from spark_jobs.gold_dims import merge_dim_listing, merge_dim_product
    except ImportError:
        raise SystemExit("--with-dims needs spark_jobs/gold_dims.py (Ali's MERGE for dim_product / dim_listing). "
                         "Run without --with-dims until it exists.")
    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {catalog}.gold")
    merge_dim_product(spark, keyed, catalog)
    merge_dim_listing(spark, keyed, catalog)
    return spark.table(f"{catalog}.gold.dim_product"), spark.table(f"{catalog}.gold.dim_listing")


def print_report(fact, days: list):
    latest = max(days)
    # read the stores from the data, not a hardcoded list (a new store must not disappear)
    platforms = sorted(r["platform_key"] for r in fact.select("platform_key").distinct().collect())
    per_day_total = sum((F.col(p) for p in platforms), F.lit(0))

    print("\n=== rows per day and store ===")
    (fact.groupBy("dt").pivot("platform_key", platforms).agg(F.count(F.lit(1)))
         .fillna(0).withColumn("total", per_day_total).orderBy("dt").show(200))

    print("=== distinct products and products on both stores, per day ===")
    per_product = fact.groupBy("dt", "product_key").agg(F.countDistinct("platform_key").alias("stores"))
    (per_product.groupBy("dt")
        .agg(F.count("*").alias("distinct_products"),
             F.sum((F.col("stores") == 2).cast("int")).alias("on_both_stores"))
        .orderBy("dt").show(200))

    total = fact.select("product_key").distinct().count()
    both_today = per_product.filter((F.col("dt") == F.lit(latest).cast("date")) & (F.col("stores") == 2)).count()
    print(f"[GOLD] distinct products over all days: {total}")
    print(f"[GOLD] products seen on both stores on {latest}: {both_today}")


def silver_days(keyed) -> list:
    """Sorted 'YYYY-MM-DD' strings for the days in the input; null dt values are left out."""
    values = (r["d"] for r in keyed.select(F.date_format("dt", "yyyy-MM-dd").alias("d")).distinct().collect())
    return sorted(d for d in values if d is not None)


def calendar_range(days: list) -> tuple:
    """dim_date covers the contract range and grows when Silver has days outside it."""
    first = date.fromisoformat(days[0])
    last = date.fromisoformat(days[-1])
    return (min(DATE_START, date(first.year, 1, 1)),
            max(DATE_END, date(last.year, 12, 31)))


def process(spark, silver, *, run_id: str, dry_run: bool = False, catalog: str = ICEBERG_CATALOG,
            local_output: str = None, with_dims: bool = False) -> int:
    """Everything after reading Silver. Returns the exit code (0 ok, 1 a check failed)."""
    keyed = add_keys(silver).cache()
    days = silver_days(keyed)
    if not days:
        print("[GOLD] no usable dt values in Silver (dt is null) - nothing to do")
        return 1
    print(f"[GOLD] run={run_id} days: {days[0]} .. {days[-1]} ({len(days)})")

    start, end = calendar_range(days)
    dim_date, dim_platform = build_dim_date(spark, start, end), build_dim_platform(spark)
    fact = build_fact_price(keyed, run_id).cache()

    # every check runs before the first write
    results = run_all_checks(fact, silver, dim_platform, dim_date)
    print_checks(results)
    if not all_passed(results):
        failed = [name for name, passed, _ in results if not passed]
        print(f"[GOLD] checks FAILED ({', '.join(failed)}) - nothing written")
        return 1

    # Ali's MERGE writes dim_product / dim_listing; only run it once the checks above pass
    if with_dims:
        if dry_run or local_output:
            print("[GOLD] --with-dims skipped in a dry run / local run (the MERGE would write)")
        else:
            dim_product, dim_listing = merge_dimensions(spark, keyed, catalog)
            fk = check_products_have_listings(fact, dim_product, dim_listing)
            print_checks([fk])
            if not fk[1]:
                print("[GOLD] fact_price NOT written: dimensions were merged but the FK check failed")
                return 1

    print_report(fact, days)

    if dry_run:
        print("[GOLD] --dry-run: nothing written")
        return 0

    written = write_gold(spark, fact, dim_date, dim_platform, days, catalog=catalog, local_output=local_output)
    print("[GOLD] written:")
    for name, target in written.items():
        print(f"[GOLD]   {name:<13} -> {target}")
    return 0


def main():
    args = parse_args()
    spark = get_spark("crossprice-silver-to-gold")
    run_id = new_run_id()
    print(f"[GOLD] category={args.category} date={'ALL' if args.all else args.date}")

    silver = load_silver(spark, args).cache()
    if silver.rdd.isEmpty():
        print(f"[GOLD] no rows in silver.products for category '{args.category}' "
              f"and {'any day' if args.all else args.date} - nothing to do")
        spark.stop()
        sys.exit(1)

    code = process(spark, silver, run_id=run_id, dry_run=args.dry_run, local_output=args.local_output,
                   with_dims=args.with_dims)
    spark.stop()
    sys.exit(code)


if __name__ == "__main__":
    main()