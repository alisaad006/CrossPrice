"""Gold quality checks. Every check runs BEFORE any write; one failure stops the run.

Each check returns (name, passed, detail) so it is easy to unit test.
A check that cannot run yet (Ali's dimensions are not built) returns passed=True with a
detail that starts with "skipped" - the report prints it as SKIP.
"""

from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

# same bounds as Silver validation: one source of truth
from spark_jobs.silver_validation import MAX_PRICE, MIN_PRICE

KEY_COLUMNS = ["product_key", "listing_key", "platform_key", "date_key"]
SKIPPED = "skipped"


def _blank(col: str) -> Column:
    return F.col(col).isNull() | (F.trim(F.col(col).cast("string")) == "")


def check_row_count_matches_silver(fact: DataFrame, silver: DataFrame):
    """Rows in fact_price for a day == rows in silver.products for that day."""
    name = "row count matches Silver"
    f = fact.groupBy("dt").agg(F.count("*").alias("fact_rows"))
    s = silver.groupBy("dt").agg(F.count("*").alias("silver_rows"))
    bad = (f.join(s, "dt", "full_outer")
            .fillna(0, subset=["fact_rows", "silver_rows"])
            .filter(F.col("fact_rows") != F.col("silver_rows"))
            .orderBy("dt").collect())
    detail = f"fact={fact.count()} silver={silver.count()}"
    if bad:
        detail += " | days that differ: " + ", ".join(
            f"{r['dt']} (fact {r['fact_rows']} / silver {r['silver_rows']})" for r in bad[:5])
    return name, not bad, detail


def check_unique_grain(fact: DataFrame):
    """No two rows with the same listing_key + dt."""
    name = "unique grain (listing_key + dt)"
    dups = fact.groupBy("listing_key", "dt").count().filter(F.col("count") > 1).count()
    return name, dups == 0, f"{dups} listing/day pairs appear more than once"


def check_no_empty_keys(fact: DataFrame):
    """product_key, listing_key, platform_key, date_key are never null or empty."""
    name = "no empty keys"
    row = fact.agg(*[F.sum(_blank(c).cast("int")).alias(c) for c in KEY_COLUMNS]).collect()[0]
    bad = {c: (row[c] or 0) for c in KEY_COLUMNS}
    total = sum(bad.values())
    detail = f"{total} empty key values" + (f" ({', '.join(f'{c}={n}' for c, n in bad.items() if n)})" if total else "")
    return name, total == 0, detail


def check_known_platform(fact: DataFrame, dim_platform: DataFrame):
    """platform_key exists in dim_platform."""
    name = "known platform"
    bad = fact.join(dim_platform.select("platform_key"), "platform_key", "left_anti").count()
    return name, bad == 0, f"{bad} rows with a store that is not in dim_platform"


def check_known_date(fact: DataFrame, dim_date: DataFrame):
    """date_key exists in dim_date."""
    name = "known date"
    bad = fact.join(dim_date.select("date_key"), "date_key", "left_anti").count()
    return name, bad == 0, f"{bad} rows with a day that is not in dim_date"


def check_valid_price(fact: DataFrame):
    """price > 0 and inside the Silver limits."""
    name = "valid price"
    bad = fact.filter(F.col("price").isNull() | (F.col("price") <= 0)
                      | (F.col("price") < MIN_PRICE) | (F.col("price") > MAX_PRICE)).count()
    return name, bad == 0, f"{bad} rows with price missing, <= 0 or outside {MIN_PRICE:,}..{MAX_PRICE:,}"


def check_products_have_listings(fact: DataFrame, dim_product: DataFrame = None, dim_listing: DataFrame = None):
    """After Ali's MERGE: every product_key is in dim_product and every listing_key in dim_listing."""
    name = "products and listings exist in dimensions"
    if dim_product is None or dim_listing is None:
        return name, True, f"{SKIPPED} (dim_product / dim_listing not built in this run)"
    no_product = (fact.select("product_key").distinct()
                  .join(dim_product.select("product_key"), "product_key", "left_anti").count())
    no_listing = (fact.select("listing_key").distinct()
                  .join(dim_listing.select("listing_key"), "listing_key", "left_anti").count())
    return (name, no_product == 0 and no_listing == 0,
            f"{no_product} product keys missing in dim_product, {no_listing} listing keys missing in dim_listing")


def run_all_checks(fact, silver, dim_platform, dim_date, dim_product=None, dim_listing=None) -> list:
    return [
        check_row_count_matches_silver(fact, silver),
        check_unique_grain(fact),
        check_no_empty_keys(fact),
        check_known_platform(fact, dim_platform),
        check_known_date(fact, dim_date),
        check_valid_price(fact),
        check_products_have_listings(fact, dim_product, dim_listing),
    ]


def all_passed(results: list) -> bool:
    return all(passed for _, passed, _ in results)


def print_checks(results: list):
    print("\n=== gold checks (all must pass before anything is written) ===")
    for name, passed, detail in results:
        status = "SKIP" if passed and detail.startswith(SKIPPED) else ("PASS" if passed else "FAIL")
        print(f"[GOLD] {status}  {name:<42} {detail}")