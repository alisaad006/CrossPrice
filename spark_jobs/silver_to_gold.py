r"""
Silver -> Gold job: builds the whole Gold star schema for the days asked.

Steps: read silver.products -> add keys -> build dim_date / dim_platform / dim_product / dim_listing
       / fact_price -> run the quality checks -> (only if every check passes) write:
       MERGE dim_product + dim_listing first, then the small dims and fact_price,
       then rebuild the 4 serving tables the API reads (spark_jobs/gold_views.py).

One failed check = nothing is written and the job exits with code 1.
fact_price is replaced day by day, so running a day twice gives the same result.

Run from the project root on Windows:
    .\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --date 2026-11-19
    .\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --all
    .\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --all --dry-run     (no writing)
    .\scripts\run_spark_job.ps1 spark_jobs/silver_to_gold.py --all --no-dims     (fact + small dims only)
"""

import argparse
import sys
from datetime import date, datetime, timezone

from pyspark.sql import functions as F

from spark_jobs.gold_checks import all_passed, print_checks, run_all_checks
from spark_jobs.gold_dims import (build_dim_listing, build_dim_product, merge_dim_listing, merge_dim_product,
                                  write_dims_local)
from spark_jobs.gold_views import refresh_serving_tables
from spark_jobs.gold_tables import (DATE_END, DATE_START, add_keys, build_dim_date, build_dim_platform,
                                    build_fact_price)
from spark_jobs.gold_writer import gold_namespace, write_gold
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
    p.add_argument("--no-dims", action="store_true",
                   help="skip dim_product / dim_listing (fact_price, dim_date, dim_platform only)")
    p.add_argument("--with-dims", action="store_true", help=argparse.SUPPRESS)   # old flag, dims are on by default
    p.add_argument("--serving-only", action="store_true",
                   help="only rebuild the serving and insight tables (v_*) from the Gold already there")
    p.add_argument("--silver-path", default=None, help="read Silver Parquet from here instead of Iceberg (tests)")
    p.add_argument("--local-output", default=None, help="write Parquet folders here instead of Iceberg (tests)")
    return p.parse_args(argv)


def load_silver(spark, args, catalog: str = ICEBERG_CATALOG):
    df = spark.read.parquet(args.silver_path) if args.silver_path else spark.table(f"{catalog}.silver.products")
    df = df.filter(F.col("category") == args.category)
    if not args.all:
        df = df.filter(F.col("dt") == F.lit(args.date).cast("date"))
    return df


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
            local_output: str = None, with_dims: bool = True, category: str = "mobiles") -> int:
    """Everything after reading Silver. Returns the exit code (0 ok, 1 a check failed).
    Phones go to the "gold" namespace; any other category to its own (laptops -> gold_laptops)."""
    namespace = gold_namespace(category)
    keyed = add_keys(silver).cache()
    days = silver_days(keyed)
    if not days:
        print("[GOLD] no usable dt values in Silver (dt is null) - nothing to do")
        return 1
    print(f"[GOLD] run={run_id} days: {days[0]} .. {days[-1]} ({len(days)})")

    start, end = calendar_range(days)
    dim_date, dim_platform = build_dim_date(spark, start, end), build_dim_platform(spark)
    fact = build_fact_price(keyed, run_id).cache()

    dim_product = build_dim_product(keyed).cache() if with_dims else None
    dim_listing = build_dim_listing(keyed).cache() if with_dims else None

    # every check runs before the first write (with dims: every fact key must exist in them)
    results = run_all_checks(fact, silver, dim_platform, dim_date, dim_product, dim_listing)
    print_checks(results)
    if not all_passed(results):
        failed = [name for name, passed, _ in results if not passed]
        print(f"[GOLD] checks FAILED ({', '.join(failed)}) - nothing written")
        return 1

    print_report(fact, days)

    if dry_run:
        print("[GOLD] --dry-run: nothing written")
        return 0

    written = {}
    if with_dims:
        # dims first: if the fact write then fails, the dims only hold extra keys (harmless);
        # the other way round the API would see prices for products that are not in dim_product
        if local_output:
            written.update(write_dims_local(spark, keyed, local_output))
        else:
            spark.sql(f"CREATE NAMESPACE IF NOT EXISTS {catalog}.{namespace}")
            merge_dim_product(spark, keyed, catalog, namespace)
            merge_dim_listing(spark, keyed, catalog, namespace)
            written.update({n: f"{catalog}.{namespace}.{n}" for n in ("dim_product", "dim_listing")})
    written.update(write_gold(spark, fact, dim_date, dim_platform, days, catalog=catalog, local_output=local_output,
                              namespace=namespace))
    if with_dims:
        # the tables the API reads (v_latest_prices, ..., and the insight tables), rebuilt from ALL of Gold, not just this batch
        written.update(refresh_serving_tables(spark, catalog=catalog, local_output=local_output,
                                              namespace=namespace, category=category))
    print("[GOLD] written:")
    for name, target in written.items():
        print(f"[GOLD]   {name:<18} -> {target}")
    return 0


def main():
    args = parse_args()
    spark = get_spark("crossprice-silver-to-gold")
    run_id = new_run_id()
    if args.serving_only:
        written = refresh_serving_tables(spark, catalog=ICEBERG_CATALOG, local_output=args.local_output,
                                         namespace=gold_namespace(args.category), category=args.category)
        for name, target in written.items():
            print(f"[GOLD]   {name:<18} -> {target}")
        spark.stop()
        sys.exit(0)
    print(f"[GOLD] category={args.category} date={'ALL' if args.all else args.date}")

    silver = load_silver(spark, args).cache()
    if silver.rdd.isEmpty():
        print(f"[GOLD] no rows in silver.products for category '{args.category}' "
              f"and {'any day' if args.all else args.date} - nothing to do")
        spark.stop()
        sys.exit(1)

    code = process(spark, silver, run_id=run_id, dry_run=args.dry_run, local_output=args.local_output,
                   with_dims=not args.no_dims, category=args.category)
    spark.stop()
    sys.exit(code)


if __name__ == "__main__":
    main()