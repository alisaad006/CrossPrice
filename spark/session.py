import os

from pyspark.sql import SparkSession


def get_spark(app="lakehouse"):
    return (
        SparkSession.builder.appName(app)
        .config(
            "spark.sql.extensions",
            "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
        )
        .config("spark.sql.catalog.ice", "org.apache.iceberg.spark.SparkCatalog")
        .config("spark.sql.catalog.ice.type", "rest")
        .config("spark.sql.catalog.ice.uri", os.environ["ICEBERG_REST_URI"])
        .config("spark.sql.catalog.ice.warehouse", "s3://warehouse/")
        .config("spark.sql.catalog.ice.io-impl", "org.apache.iceberg.aws.s3.S3FileIO")
        .config("spark.sql.catalog.ice.s3.endpoint", os.environ["S3_ENDPOINT"])
        .config("spark.sql.catalog.ice.s3.path-style-access", "true")
        .config("spark.sql.catalog.ice.client.region", os.environ["AWS_REGION"])
        .config("spark.sql.session.timeZone", "UTC")
        .getOrCreate()
    )
