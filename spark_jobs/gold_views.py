"""The four serving tables the API reads, rebuilt by Spark at the end of every Gold run.

Why tables and not Trino views: our Iceberg REST catalog (tabulario/iceberg-rest 0.6.0) has no
view endpoints, so `CREATE VIEW` fails in Trino ("No route for request: GET v1/namespaces/gold/views/...").
The tables have exactly the names and columns of the views in warehouse/views/*.sql and
docs/data_contract.md, so the API does not change. If the catalog is upgraded to one that supports
views, drop these four tables and run scripts/create_gold_views.ps1 instead.

They are always built from the WHOLE Gold tables (all days), not from the batch just processed,
so running a single day still gives a correct history and latest-day view.
"""

from pyspark.sql import DataFrame, SparkSession, Window
from pyspark.sql import functions as F

SERVING_TABLES = ["v_latest_prices", "v_price_comparison", "v_price_history", "v_matched_products"]


MAX_STORE_AGE_DAYS = 3   # a store whose newest day is older than this (vs. the newest day overall) is left out


def _latest_day(fact: DataFrame) -> DataFrame:
    """Each store's newest day. If one store was not scraped today (e.g. the Noon task did not run),
    its last prices are still shown instead of the store disappearing — but only if they are at most
    MAX_STORE_AGE_DAYS older than the newest day overall."""
    per_store = fact.groupBy(F.col("platform_key").alias("_p")).agg(F.max("dt").alias("_store_latest"))
    overall = fact.agg(F.max("dt").alias("_latest"))
    fresh = (per_store.crossJoin(overall)
             .filter(F.col("_store_latest") >= F.date_sub(F.col("_latest"), MAX_STORE_AGE_DAYS))
             .select("_p", "_store_latest"))
    return (fact.join(fresh, (fact.platform_key == fresh._p) & (fact.dt == fresh._store_latest))
                .drop("_p", "_store_latest"))


# ---------------------------------------------------------------- trusted prices (4 Dec 2026)
JUMP_FACTOR = 1.6        # a day's price this many times the store's recent median is a scraping/placeholder spike
DROP_FACTOR = 1 / 3      # ... or this far below it
RECENT_DAYS = 14
MIN_RECENT_DAYS = 3      # needs this many earlier days before a spike can be judged
STORE_GAP = 1.4          # one store this many times the other: the expensive side must be well established
PLACEHOLDER = r"^(9{5,}|9[0-9]?8{3,}|(\d)\2{4,})(\.0+)?$"     # 99999, 98888, 11111: sellers' "call us" prices


def trusted_fact(fact: DataFrame) -> DataFrame:
    """fact_price without the (product, store, day) prices that are almost certainly wrong, for everything that
    shows "today" or compares stores. v_price_history keeps the raw prices.

    A. a day whose lowest price is > JUMP_FACTOR x (or < DROP_FACTOR x) the median of that store's previous
       RECENT_DAYS days, when there are at least MIN_RECENT_DAYS of them (Poco F8 Pro: +95% in a week);
    B. on a day both stores sell the product and one is more than STORE_GAP x the other, the expensive side is
       dropped when it is new (fewer than MIN_RECENT_DAYS days seen) or looks like a placeholder (99,999)."""
    daily = fact.groupBy("product_key", "platform_key", "dt").agg(F.min("price").alias("_p"))
    hist = Window.partitionBy("product_key", "platform_key").orderBy("dt")
    recent = hist.rowsBetween(-RECENT_DAYS, -1)
    daily = (daily.withColumn("_med", F.percentile_approx("_p", 0.5).over(recent))
                  .withColumn("_n", F.count("_p").over(recent))
                  .withColumn("_seen", F.count("_p").over(hist.rowsBetween(Window.unboundedPreceding, 0))))
    spike = (F.col("_n") >= MIN_RECENT_DAYS) & ((F.col("_p") > F.col("_med") * JUMP_FACTOR) | (F.col("_p") < F.col("_med") * DROP_FACTOR))
    day = Window.partitionBy("product_key", "dt")
    daily = (daily.withColumn("_lo", F.min("_p").over(day)).withColumn("_stores", F.count("_p").over(day)))
    unverified = ((F.col("_stores") >= 2) & (F.col("_p") > F.col("_lo") * STORE_GAP)
                  & ((F.col("_seen") < MIN_RECENT_DAYS) | F.col("_p").cast("decimal(12,2)").cast("string").rlike(PLACEHOLDER)))
    bad = daily.filter(spike | unverified).select("product_key", "platform_key", "dt")
    return fact.join(bad, ["product_key", "platform_key", "dt"], "left_anti")


def build_latest_prices(fact, dim_product, dim_listing, dim_platform) -> DataFrame:
    """Cheapest offer per product per store on that store's newest day (ties: smaller listing_key),
    with that listing's stock status as the store showed it (unknown when the card did not say)."""
    day = _latest_day(fact)
    by_store = Window.partitionBy("product_key", "platform_key")
    ranked = (day.withColumn("listings", F.count(F.lit(1)).over(by_store))
                 .withColumn("rn", F.row_number().over(by_store.orderBy("price", "listing_key")))
                 .filter("rn = 1"))
    return (ranked.join(dim_product.select("product_key", "brand", "model", "storage", "storage_gb", "condition"), "product_key")
                  .join(dim_platform.select("platform_key", "platform_name"), "platform_key")
                  .join(dim_listing.select("listing_key", "url", "image_url", "color"), "listing_key", "left")
                  .select("product_key", "brand", "model", "storage", F.col("storage_gb").cast("int"), "condition",
                          "platform_key", "platform_name", "dt", F.col("price").cast("decimal(12,2)"),
                          "url", "image_url", "color", F.col("listings").cast("long"),
                          F.coalesce(F.col("stock_status"), F.lit("unknown")).alias("stock_status")))


def build_price_comparison(fact, dim_product) -> DataFrame:
    """Products sold by both stores (each store's newest day), side by side (a tie counts as amazon)."""
    lowest = _latest_day(fact).groupBy("product_key").agg(
        F.max("dt").alias("dt"),
        F.min(F.when(F.col("platform_key") == "amazon", F.col("price"))).alias("amazon_price"),
        F.min(F.when(F.col("platform_key") == "noon", F.col("price"))).alias("noon_price"))
    both = lowest.filter(F.col("amazon_price").isNotNull() & F.col("noon_price").isNotNull())
    saving = F.abs(F.col("amazon_price") - F.col("noon_price"))
    return (both.join(dim_product.select("product_key", "brand", "model", "storage", "storage_gb", "condition"), "product_key")
                .select("product_key", "brand", "model", "storage", F.col("storage_gb").cast("int"), "condition", "dt",
                        F.col("amazon_price").cast("decimal(12,2)"), F.col("noon_price").cast("decimal(12,2)"),
                        F.when(F.col("amazon_price") <= F.col("noon_price"), "amazon").otherwise("noon").alias("cheapest_platform"),
                        saving.cast("decimal(13,2)").alias("saving"),
                        F.round(saving * 100.0 / F.greatest("amazon_price", "noon_price"), 1).cast("double").alias("saving_pct")))


def build_price_history(fact) -> DataFrame:
    """Lowest price of a product on a store, for every day in Gold."""
    return (fact.groupBy("product_key", "platform_key", "dt", "date_key")
                .agg(F.min("price").cast("decimal(12,2)").alias("price"))
                .select("product_key", "platform_key", "dt", F.col("date_key").cast("int"), "price"))


def build_matched_products(fact, dim_product, dim_listing) -> DataFrame:
    """Every product with its listings, stores, colors and whether both stores sell it."""
    facts = fact.groupBy("product_key").agg(
        F.countDistinct("listing_key").cast("long").alias("listings"),
        F.array_sort(F.collect_set("platform_key")).alias("platforms"),
        F.min("dt").alias("first_seen"), F.max("dt").alias("last_seen"))
    colors = dim_listing.groupBy("product_key").agg(F.array_sort(F.collect_set("color")).alias("colors"))  # set drops nulls
    return (facts.join(dim_product.select("product_key", "brand", "model", "storage", "storage_gb", "condition"), "product_key")
                 .join(colors, "product_key", "left")
                 .select("product_key", "brand", "model", "storage", F.col("storage_gb").cast("int"), "condition", "listings",
                         "platforms",
                         F.coalesce("colors", F.array().cast("array<string>")).alias("colors"),
                         (F.array_contains("platforms", "amazon") & F.array_contains("platforms", "noon")).alias("on_both_stores"),
                         "first_seen", "last_seen"))


def build_serving(fact, dim_product, dim_listing, dim_platform) -> dict:
    trusted = trusted_fact(fact)
    return {
        "v_latest_prices": build_latest_prices(trusted, dim_product, dim_listing, dim_platform),
        "v_price_comparison": build_price_comparison(trusted, dim_product),
        "v_price_history": build_price_history(fact),
        "v_matched_products": build_matched_products(fact, dim_product, dim_listing),
    }


def _optional(spark: SparkSession, catalog, name: str, local_output):
    """A Silver table the insights use if it exists (it does not in some local tests)."""
    if local_output:
        return None
    try:
        df = spark.table(f"{catalog}.{name}")
        df.limit(0).collect()
        return df
    except Exception:  # table missing: that insight is skipped
        return None


def _of_category(df, category: str):
    """silver.quarantine / silver.run_log hold every category: keep this one (None stays None)."""
    return None if df is None else df.filter(F.col("category") == category)


def refresh_serving_tables(spark: SparkSession, catalog: str = None, local_output: str = None,
                           namespace: str = "gold", category: str = "mobiles") -> dict:
    """Rebuild the serving and insight tables from the whole Gold layer of one category. Returns {name: location}.
    Phones get every insight (the site's Insights page). Other categories get the four serving tables and the
    insights that do not assume phones (no generations, storage ladder, phone price bands or colours)."""
    if local_output:
        base = local_output.rstrip("/")
        read = lambda n: spark.read.parquet(f"{base}/{n}")  # noqa: E731
    else:
        read = lambda n: spark.table(f"{catalog}.{namespace}.{n}")  # noqa: E731
    fact, dim_product, dim_listing = read("fact_price"), read("dim_product"), read("dim_listing")
    tables = build_serving(fact, dim_product, dim_listing, read("dim_platform"))
    from spark_jobs.gold_insights import GENERIC_INSIGHTS, build_insights   # here: gold_insights imports _latest_day
    insights = build_insights(trusted_fact(fact), dim_product, dim_listing,
                              quarantine=_of_category(_optional(spark, catalog, "silver.quarantine", local_output), category),
                              run_log=_of_category(_optional(spark, catalog, "silver.run_log", local_output), category))
    if category != "mobiles":
        insights = {k: v for k, v in insights.items() if k in GENERIC_INSIGHTS}
    tables.update(insights)
    out = {}
    for name, df in tables.items():
        if local_output:
            df.write.mode("overwrite").parquet(f"{base}/{name}")
            out[name] = f"{base}/{name}"
        else:
            target = f"{catalog}.{namespace}.{name}"
            df = spark.createDataFrame(df.collect(), df.schema)   # small; same planning issue as gold_dims._materialise
            df.writeTo(target).tableProperty("format-version", "2").createOrReplace()
            out[name] = target
    return out
