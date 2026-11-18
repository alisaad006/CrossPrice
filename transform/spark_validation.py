
"""
PySpark validation for CrossPrice.

Runs AFTER Spark cleaning.
Splits records into valid and quarantine DataFrames.
"""

from pyspark.sql import DataFrame
from pyspark.sql import functions as F

MIN_PRICE = 1000
ALLOWED_SOURCES = ["amazon", "noon"]
REQUIRED_FIELDS = ("title", "price", "url", "source")


def validate_dataframe(df: DataFrame):

    # 1. Check required fields
    missing_field = None

    for field in REQUIRED_FIELDS:
        condition = (
            F.col(field).isNull()
            | (F.trim(F.col(field).cast("string")) == "")
        )

        missing_field = (
            condition if missing_field is None
            else missing_field | condition
        )

    # 2. Normalize price for validation only
    clean_price = F.regexp_replace(
        F.col("price").cast("string"),
        r"(?i)^EGP\s*",
        ""
    )

    clean_price = F.regexp_replace(clean_price, ",", "")

    numeric_price = F.expr(
        "try_cast(trim(price_value) as double)"
    )

    # Add temporary numeric column for safe validation
    df_with_price = df.withColumn(
        "price_value",
        clean_price
    )

    numeric_price = F.expr(
        "try_cast(trim(price_value) as double)"
    )

    price_valid = (
        numeric_price.isNotNull()
        & (~F.isnan(numeric_price))
        & (~numeric_price.isin(float("inf"), float("-inf")))
        & (numeric_price >= MIN_PRICE)
    )

    # 3. URL validation
    url_valid = F.col("url").rlike(r"^https?://")

    # 4. Source whitelist
    source_valid = F.col("source").isin(ALLOWED_SOURCES)

    # 5. Assign first failing validation reason
    validated_df = df_with_price.withColumn(
        "quarantine_reason",
        F.when(missing_field, "missing field")
         .when(~price_valid, "price out of range")
         .when(~url_valid, "invalid url")
         .when(~source_valid, "invalid source")
         .otherwise(None)
    )

    # 6. Split valid and quarantine records
    valid_df = (
        validated_df
        .filter(F.col("quarantine_reason").isNull())
        .drop("quarantine_reason", "price_value")
    )

    quarantine_df = validated_df.filter(
        F.col("quarantine_reason").isNotNull()
    ).drop("price_value")

    return valid_df, quarantine_df
