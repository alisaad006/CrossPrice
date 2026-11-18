from pyspark.sql import Column, DataFrame
from pyspark.sql import functions as F

ALLOWED_SOURCES = ["amazon", "noon"]
ALLOWED_CURRENCIES = ["EGP"]
MIN_PRICE = 1_000        # EGP - below this it's an accessory or a parsing mistake
MAX_PRICE = 500_000      # EGP - above this it's almost certainly a parsing mistake
MAX_FUTURE_HOURS = 24    # scraped_at can't be in the future (allows clock skew)


def _blank(col: str) -> Column:
    return F.col(col).isNull() | (F.trim(F.col(col).cast("string")) == "")


def error_rules() -> dict:
    """reason -> condition that means "this rule FAILED" (row goes to quarantine)."""
    return {
        "missing_title":       _blank("title"),
        "missing_url":         _blank("url"),
        "invalid_url":         ~_blank("url") & ~F.col("url").rlike(r"^https?://"),
        "invalid_source":      ~F.col("source").isin(ALLOWED_SOURCES) | F.col("source").isNull(),
        "missing_product_id":  _blank("source_product_id"),
        "missing_price":       F.col("price").isNull(),
        "price_out_of_range":  F.col("price").isNotNull()
                               & ((F.col("price") < MIN_PRICE) | (F.col("price") > MAX_PRICE)),
        "invalid_currency":    F.col("price").isNotNull()
                               & (F.col("currency").isNull() | ~F.col("currency").isin(ALLOWED_CURRENCIES)),
        "missing_scraped_at":  F.col("scraped_at").isNull(),
        "scraped_at_in_future": F.col("scraped_at") >
                               F.current_timestamp() + F.expr(f"INTERVAL {MAX_FUTURE_HOURS} HOURS"),
        "invalid_rating":      F.col("rating").isNotNull() & ((F.col("rating") < 0) | (F.col("rating") > 5)),
        "missing_brand":       _blank("brand"),
        "missing_model":       _blank("model"),
        # storage drives the price a lot, so a phone without it can't be compared
        "missing_storage":     _blank("storage"),
    }


def warning_rules() -> dict:
    """reason -> condition for a problem that is reported but keeps the row in Silver."""
    return {
        "missing_color":       _blank("color"),
        "missing_rating":      F.col("rating").isNull(),
        "unknown_stock":       F.col("stock_status") == "unknown",
    }


def _reasons(rules: dict) -> Column:
    """Array with the name of every rule that failed (empty array = all good)."""
    return F.filter(
        F.array(*[F.when(cond, F.lit(name)) for name, cond in rules.items()]),
        lambda x: x.isNotNull(),
    )


def validate_dataframe(df: DataFrame):
    """Return (valid_df, quarantine_df).

    valid_df      : same columns as the input; warnings appended to quality_flags
    quarantine_df : input columns + quarantine_reasons (array), quarantine_reason
                    (first one, for quick grouping) and quarantined_at
    """
    checked = (
        df.withColumn("quarantine_reasons", _reasons(error_rules()))
          .withColumn("_warnings", _reasons(warning_rules()))
    )

    valid = (
        checked.filter(F.size("quarantine_reasons") == 0)
        .withColumn("quality_flags",
                    F.array_distinct(F.concat(F.coalesce("quality_flags", F.array().cast("array<string>")),
                                              F.col("_warnings"))))
        .select(*df.columns)
    )

    quarantine = (
        checked.filter(F.size("quarantine_reasons") > 0)
        .withColumn("quarantine_reason", F.col("quarantine_reasons")[0])
        .withColumn("quarantined_at", F.current_timestamp())
        .drop("_warnings")
    )
    return valid, quarantine
