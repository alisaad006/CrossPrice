"""Insight tables for the website's Insights page, rebuilt by Spark at the end of every Gold run.

They answer market questions from the star schema (fact_price + dims), so the API only reads them:

  v_market_daily      per day: products/listings per store, how often each store is cheaper, average saving
  v_price_moves       per product per store: price now vs about a week ago, and min/max over the last 30 days
  v_generation_index  per day, generation (iPhone 15, Galaxy S25, Redmi Note 14 ...) and condition: average and lowest price
  v_brand_summary     latest prices: per brand, phones, offers per store, lowest/average price, which store is cheaper
  v_storage_ladder    latest prices: what each step up in storage costs (and per extra GB)
  v_condition_gap     latest prices: new vs refurbished vs used for the same phone
  v_price_bands       latest prices: how many phones each store has in each price band
  v_color_premium     latest prices: is one color dearer than another for the same phone
  v_competition       latest prices: listings (sellers) per phone per store and the price spread between them
  v_stock             latest prices: listings per stock status per store
  v_pipeline_daily    per day and store: rows and products that reached Gold
  v_quality_daily     per day, store and reason: rows Silver quarantined (from silver.quarantine)
  v_runs              the last Silver runs (from silver.run_log)

Like gold_views, they are tables (our Iceberg REST catalog has no views) and are always built from the
whole Gold layer. Columns: docs/data_contract.md section 2b.
"""

from pyspark.sql import DataFrame, Window
from pyspark.sql import functions as F

from spark_jobs.gold_views import _latest_day

INSIGHT_TABLES = ["v_market_daily", "v_price_moves", "v_generation_index", "v_storage_ladder", "v_condition_gap",
                  "v_price_bands", "v_color_premium", "v_competition", "v_stock", "v_pipeline_daily", "v_brand_summary"]
SILVER_INSIGHT_TABLES = ["v_quality_daily", "v_runs"]

MOVE_DAYS = 7          # "price a week ago"
RANGE_DAYS = 30        # window for min/max price
BANDS = [(0, 10000, "< 10K"), (10000, 20000, "10K-20K"), (20000, 30000, "20K-30K"), (30000, 50000, "30K-50K"),
         (50000, 80000, "50K-80K"), (80000, None, "80K +")]
PRODUCT = ["brand", "model", "storage", "storage_gb", "condition"]

MONEY = "decimal(12,2)"


def _generation(model_col) -> F.Column:
    """The model without its variant words: 'iPhone 15 Pro Max' -> 'iPhone 15', 'iPhone 16e' -> 'iPhone 16',
    'Galaxy S25 Ultra' -> 'Galaxy S25', 'Redmi Note 14 Pro+' -> 'Redmi Note 14', 'Oppo Reno 14 F' -> 'Oppo Reno 14'."""
    iphone = F.regexp_extract(model_col, r"^(iPhone (\d+|Air|SE|XS|XR|X))", 1)
    other = F.trim(F.regexp_replace(
        model_col, r"(?i)(\s+(pro\+?|max|plus|ultra|lite|fe|edge|neo|prime|mini|play|smart|power|f|\+))+$", ""))
    return F.when(iphone != "", iphone).otherwise(other)


def _pct(part, whole):
    return F.when(whole > 0, F.round(part * 100.0 / whole, 1)).cast("double")


def _daily_store_price(fact: DataFrame) -> DataFrame:
    """Lowest price of each product on each store on each day."""
    return fact.groupBy("product_key", "platform_key", "dt").agg(F.min("price").alias("price"))


def _products(dim_product: DataFrame) -> DataFrame:
    return dim_product.select("product_key", *PRODUCT).withColumn("storage_gb", F.col("storage_gb").cast("int"))


# --------------------------------------------------------------------------- over time
def build_market_daily(fact: DataFrame) -> DataFrame:
    daily = _daily_store_price(fact)
    side = daily.groupBy("product_key", "dt").agg(
        F.min(F.when(F.col("platform_key") == "amazon", F.col("price"))).alias("a"),
        F.min(F.when(F.col("platform_key") == "noon", F.col("price"))).alias("n"))
    both = side.filter(F.col("a").isNotNull() & F.col("n").isNotNull())
    saving = F.abs(F.col("a") - F.col("n"))
    duel = both.groupBy("dt").agg(
        F.count(F.lit(1)).alias("compared"),
        F.sum(F.when(F.col("a") < F.col("n"), 1).otherwise(0)).alias("amazon_cheaper"),
        F.sum(F.when(F.col("n") < F.col("a"), 1).otherwise(0)).alias("noon_cheaper"),
        F.sum(F.when(F.col("a") == F.col("n"), 1).otherwise(0)).alias("same_price"),
        F.avg(saving).alias("avg_saving"),
        F.avg(saving * 100.0 / F.greatest("a", "n")).alias("avg_saving_pct"))
    counts = fact.groupBy("dt").agg(
        F.countDistinct(F.when(F.col("platform_key") == "amazon", F.col("product_key"))).alias("amazon_products"),
        F.countDistinct(F.when(F.col("platform_key") == "noon", F.col("product_key"))).alias("noon_products"),
        F.sum(F.when(F.col("platform_key") == "amazon", 1).otherwise(0)).alias("amazon_listings"),
        F.sum(F.when(F.col("platform_key") == "noon", 1).otherwise(0)).alias("noon_listings"))
    return (counts.join(duel, "dt", "left")
                  .select("dt",
                          *[F.col(c).cast("long") for c in ("amazon_products", "noon_products",
                                                            "amazon_listings", "noon_listings")],
                          *[F.coalesce(F.col(c), F.lit(0)).cast("long").alias(c)
                            for c in ("compared", "amazon_cheaper", "noon_cheaper", "same_price")],
                          F.col("avg_saving").cast(MONEY).alias("avg_saving"),
                          F.round("avg_saving_pct", 1).cast("double").alias("avg_saving_pct"))
                  .orderBy("dt"))


def build_price_moves(fact: DataFrame, dim_product: DataFrame) -> DataFrame:
    """Per product per store: lowest price on the store's newest day vs the earliest day in the week before it."""
    daily = _daily_store_price(fact)
    now = (_latest_day(fact).groupBy("product_key", "platform_key")
           .agg(F.max("dt").alias("now_dt")))
    now = now.join(daily, (now.product_key == daily.product_key) & (now.platform_key == daily.platform_key)
                   & (now.now_dt == daily.dt)).select(now.product_key, now.platform_key, "now_dt",
                                                     F.col("price").alias("price_now"))
    hist = daily.select(F.col("product_key").alias("_k"), F.col("platform_key").alias("_p"),
                        F.col("dt").alias("_dt"), F.col("price").alias("_price"))
    joined = now.join(hist, (now.product_key == hist._k) & (now.platform_key == hist._p))
    week = joined.filter((F.col("_dt") < F.col("now_dt"))
                         & (F.col("_dt") >= F.date_sub(F.col("now_dt"), MOVE_DAYS)))
    first = Window.partitionBy("product_key", "platform_key").orderBy("_dt")
    before = (week.withColumn("rn", F.row_number().over(first)).filter("rn = 1")
                  .select("product_key", "platform_key", F.col("_dt").alias("before_dt"),
                          F.col("_price").alias("price_before")))
    rng = (joined.filter(F.col("_dt") >= F.date_sub(F.col("now_dt"), RANGE_DAYS))
                 .groupBy("product_key", "platform_key")
                 .agg(F.min("_price").alias("min_price"), F.max("_price").alias("max_price"),
                      F.countDistinct("_dt").alias("days_seen")))
    change = F.col("price_now") - F.col("price_before")
    return (now.join(before, ["product_key", "platform_key"], "left")
               .join(rng, ["product_key", "platform_key"])
               .join(_products(dim_product), "product_key")
               .select("product_key", *PRODUCT, "platform_key", "now_dt",
                       F.col("price_now").cast(MONEY), "before_dt", F.col("price_before").cast(MONEY),
                       change.cast("decimal(13,2)").alias("change"),
                       _pct(change, F.col("price_before")).alias("change_pct"),
                       F.col("min_price").cast(MONEY), F.col("max_price").cast(MONEY),
                       _pct(F.col("max_price") - F.col("min_price"), F.col("max_price")).alias("range_pct"),
                       F.col("days_seen").cast("int")))


def build_generation_index(fact: DataFrame, dim_product: DataFrame) -> DataFrame:
    """Per day, generation and condition: average of each product's lowest price (both stores together).

    Only days on which every store was scraped: on a day one store is missing, the phones only that store
    sells drop out and the average jumps, which would look like a price move that never happened."""
    stores = fact.select("platform_key").distinct().count()
    complete = (fact.groupBy("dt").agg(F.countDistinct("platform_key").alias("_n"))
                    .filter(F.col("_n") == stores).select("dt"))
    lowest = (fact.join(complete, "dt").groupBy("product_key", "dt").agg(F.min("price").alias("price")))
    gen = lowest.join(_products(dim_product), "product_key").withColumn("generation", _generation(F.col("model")))
    return (gen.groupBy("dt", "brand", "generation", "condition")
               .agg(F.avg("price").cast(MONEY).alias("avg_price"),
                    F.min("price").cast(MONEY).alias("min_price"),
                    F.countDistinct("product_key").cast("long").alias("products"))
               .withColumn("condition", F.lower("condition"))
               .orderBy("dt", "brand", "generation", "condition"))


# --------------------------------------------------------------------------- latest prices
def _latest_lowest(fact: DataFrame, dim_product: DataFrame) -> DataFrame:
    """Each product's lowest price over both stores (each store on its newest day)."""
    low = _latest_day(fact).groupBy("product_key").agg(F.min("price").alias("price"))
    return low.join(_products(dim_product), "product_key")


def build_storage_ladder(fact: DataFrame, dim_product: DataFrame) -> DataFrame:
    low = _latest_lowest(fact, dim_product)
    step = Window.partitionBy("model", "condition").orderBy("storage_gb")
    extra_gb = F.col("storage_gb") - F.col("prev_gb")
    extra = F.col("price") - F.col("prev_price")
    return (low.withColumn("prev_gb", F.lag("storage_gb").over(step))
               .withColumn("prev_price", F.lag("price").over(step))
               .select("product_key", "brand", "model", "storage", "storage_gb", F.lower("condition").alias("condition"),
                       F.col("price").cast(MONEY), F.col("prev_gb").cast("int"),
                       extra.cast("decimal(13,2)").alias("extra_price"),
                       F.when(extra_gb > 0, F.round(extra / extra_gb, 2)).cast("double").alias("price_per_extra_gb"))
               .orderBy("model", "condition", "storage_gb"))


def build_condition_gap(fact: DataFrame, dim_product: DataFrame) -> DataFrame:
    low = _latest_lowest(fact, dim_product).withColumn("c", F.lower("condition"))
    wide = low.groupBy("brand", "model", "storage_gb").agg(
        F.min(F.when(F.col("c") == "new", F.col("price"))).alias("new_price"),
        F.min(F.when(F.col("c") == "refurbished", F.col("price"))).alias("refurbished_price"),
        F.min(F.when(F.col("c") == "used", F.col("price"))).alias("used_price"))
    off = lambda c: _pct(F.col("new_price") - F.col(c), F.col("new_price"))  # noqa: E731
    return (wide.filter(F.col("new_price").isNotNull()
                        & (F.col("refurbished_price").isNotNull() | F.col("used_price").isNotNull()))
                .select("brand", "model", F.col("storage_gb").cast("int"),
                        F.col("new_price").cast(MONEY), F.col("refurbished_price").cast(MONEY),
                        F.col("used_price").cast(MONEY),
                        off("refurbished_price").alias("refurbished_discount_pct"),
                        off("used_price").alias("used_discount_pct"))
                .orderBy("model", "storage_gb"))


def build_price_bands(fact: DataFrame) -> DataFrame:
    per_store = _latest_day(fact).groupBy("product_key", "platform_key").agg(F.min("price").alias("price"))
    band = order = None
    for i, (lo, hi, label) in reversed(list(enumerate(BANDS))):
        cond = (F.col("price") >= lo) & (F.col("price") < hi) if hi else F.col("price") >= lo
        band = F.when(cond, F.lit(label)) if band is None else F.when(cond, F.lit(label)).otherwise(band)
        order = F.when(cond, F.lit(i)) if order is None else F.when(cond, F.lit(i)).otherwise(order)
    return (per_store.withColumn("band", band).withColumn("band_order", order.cast("int"))
                     .groupBy("platform_key", "band", "band_order")
                     .agg(F.count(F.lit(1)).cast("long").alias("products"))
                     .orderBy("band_order", "platform_key"))


def build_color_premium(fact: DataFrame, dim_product: DataFrame, dim_listing: DataFrame) -> DataFrame:
    rows = (_latest_day(fact).join(dim_listing.select("listing_key", "color"), "listing_key")
            .filter(F.col("color").isNotNull() & (F.trim("color") != "")))
    by_color = rows.groupBy("product_key", "color").agg(F.min("price").alias("price"))
    per_product = Window.partitionBy("product_key")
    premium = F.col("price") - F.col("cheapest_color_price")
    return (by_color.withColumn("colors", F.count(F.lit(1)).over(per_product))
                    .withColumn("cheapest_color_price", F.min("price").over(per_product))
                    .filter("colors >= 2")
                    .join(_products(dim_product), "product_key")
                    .select("product_key", *PRODUCT, "color", F.col("price").cast(MONEY),
                            F.col("cheapest_color_price").cast(MONEY),
                            premium.cast("decimal(13,2)").alias("premium"),
                            _pct(premium, F.col("cheapest_color_price")).alias("premium_pct"),
                            F.col("colors").cast("int"))
                    .orderBy("model", "storage_gb", "condition", "price"))


def build_competition(fact: DataFrame, dim_product: DataFrame) -> DataFrame:
    per = _latest_day(fact).groupBy("product_key", "platform_key").agg(
        F.countDistinct("listing_key").alias("listings"),
        F.min("price").alias("min_price"), F.max("price").alias("max_price"))
    return (per.join(_products(dim_product), "product_key")
               .select("product_key", *PRODUCT, "platform_key", F.col("listings").cast("long"),
                       F.col("min_price").cast(MONEY), F.col("max_price").cast(MONEY),
                       _pct(F.col("max_price") - F.col("min_price"), F.col("max_price")).alias("spread_pct"))
               .orderBy(F.desc("listings"), "model"))


def build_stock(fact: DataFrame) -> DataFrame:
    return (_latest_day(fact)
            .withColumn("stock_status", F.coalesce(F.col("stock_status"), F.lit("unknown")))
            .groupBy("platform_key", "stock_status").agg(F.count(F.lit(1)).cast("long").alias("listings"))
            .orderBy("platform_key", "stock_status"))


def build_pipeline_daily(fact: DataFrame) -> DataFrame:
    return (fact.groupBy("dt", "platform_key")
                .agg(F.count(F.lit(1)).cast("long").alias("rows"),
                     F.countDistinct("product_key").cast("long").alias("products"),
                     F.max("loaded_at").alias("loaded_at"))
                .orderBy("dt", "platform_key"))


def build_brand_summary(fact: DataFrame, dim_product: DataFrame) -> DataFrame:
    """Per brand on the latest prices: how many phones, offers on each store, price range, and on the phones
    sold by both stores how often each store is cheaper and the average gap."""
    day = _latest_day(fact).join(_products(dim_product).select("product_key", "brand"), "product_key")
    per_store = day.groupBy("brand", "product_key", "platform_key").agg(F.min("price").alias("price"))
    lowest = per_store.groupBy("brand", "product_key").agg(F.min("price").alias("price"))
    sizes = lowest.groupBy("brand").agg(
        F.count(F.lit(1)).alias("phones"),
        F.min("price").alias("min_price"), F.avg("price").alias("avg_price"),
        F.expr("percentile_approx(price, 0.5)").alias("median_price"), F.max("price").alias("max_price"))
    offers = day.groupBy("brand").agg(
        F.sum(F.when(F.col("platform_key") == "amazon", 1).otherwise(0)).alias("amazon_listings"),
        F.sum(F.when(F.col("platform_key") == "noon", 1).otherwise(0)).alias("noon_listings"),
        F.countDistinct(F.when(F.col("platform_key") == "amazon", F.col("product_key"))).alias("amazon_phones"),
        F.countDistinct(F.when(F.col("platform_key") == "noon", F.col("product_key"))).alias("noon_phones"))
    side = per_store.groupBy("brand", "product_key").agg(
        F.min(F.when(F.col("platform_key") == "amazon", F.col("price"))).alias("a"),
        F.min(F.when(F.col("platform_key") == "noon", F.col("price"))).alias("n"))
    duel = (side.filter(F.col("a").isNotNull() & F.col("n").isNotNull()).groupBy("brand").agg(
        F.count(F.lit(1)).alias("on_both"),
        F.sum(F.when(F.col("a") < F.col("n"), 1).otherwise(0)).alias("amazon_cheaper"),
        F.sum(F.when(F.col("n") < F.col("a"), 1).otherwise(0)).alias("noon_cheaper"),
        F.avg(F.abs(F.col("a") - F.col("n"))).alias("avg_gap")))
    return (sizes.join(offers, "brand").join(duel, "brand", "left")
                 .select("brand", F.col("phones").cast("long"),
                         *[F.col(c).cast("long") for c in ("amazon_phones", "noon_phones", "amazon_listings", "noon_listings")],
                         *[F.col(c).cast(MONEY).alias(c) for c in ("min_price", "avg_price", "median_price", "max_price")],
                         *[F.coalesce(F.col(c), F.lit(0)).cast("long").alias(c) for c in ("on_both", "amazon_cheaper", "noon_cheaper")],
                         F.col("avg_gap").cast(MONEY).alias("avg_gap"))
                 .orderBy(F.desc("phones")))


# --------------------------------------------------------------------------- from Silver
def build_quality_daily(quarantine: DataFrame) -> DataFrame:
    """Quarantined rows per day, store and reason (one row can have several reasons)."""
    return (quarantine.select("dt", F.col("source").alias("platform_key"),
                              F.explode_outer("quarantine_reasons").alias("reason"))
                      .withColumn("reason", F.coalesce("reason", F.lit("unknown")))
                      .groupBy("dt", "platform_key", "reason").agg(F.count(F.lit(1)).cast("long").alias("rows"))
                      .orderBy("dt", "platform_key", "reason"))


def build_runs(run_log: DataFrame, last: int = 60) -> DataFrame:
    return (run_log.select("run_id", "run_at", "category", "first_day", "last_day", "days", "bronze_rows",
                           "cleaned_rows", "valid_rows", "quarantine_rows", "quarantine_rate", "status")
                   .orderBy(F.desc("run_at")).limit(last))


# insights that make sense for any category (the others assume phones: generations, storage steps, colours)
GENERIC_INSIGHTS = {"v_market_daily", "v_price_moves", "v_condition_gap", "v_competition", "v_stock",
                    "v_pipeline_daily", "v_brand_summary", "v_quality_daily", "v_runs"}


def build_insights(fact, dim_product, dim_listing, quarantine=None, run_log=None) -> dict:
    out = {
        "v_market_daily": build_market_daily(fact),
        "v_price_moves": build_price_moves(fact, dim_product),
        "v_generation_index": build_generation_index(fact, dim_product),
        "v_storage_ladder": build_storage_ladder(fact, dim_product),
        "v_condition_gap": build_condition_gap(fact, dim_product),
        "v_price_bands": build_price_bands(fact),
        "v_color_premium": build_color_premium(fact, dim_product, dim_listing),
        "v_competition": build_competition(fact, dim_product),
        "v_stock": build_stock(fact),
        "v_pipeline_daily": build_pipeline_daily(fact),
        "v_brand_summary": build_brand_summary(fact, dim_product),
    }
    if quarantine is not None:
        out["v_quality_daily"] = build_quality_daily(quarantine)
    if run_log is not None:
        out["v_runs"] = build_runs(run_log)
    return out
