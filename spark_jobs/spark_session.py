import os
import re

from pyspark.sql import SparkSession


ICEBERG_CATALOG = os.getenv("ICEBERG_CATALOG", "lake")


def get_spark(app_name: str) -> SparkSession:
    # Inside Docker, "localhost:9000" is the container itself, not MinIO,
    # so Spark uses its own endpoint variable:
    #   crossprice-spark (docker-compose)  -> http://minio:9000   (default)
    #   worker4 (bdss cluster)             -> http://host.docker.internal:9000
    endpoint = os.getenv("SPARK_MINIO_ENDPOINT", "http://minio:9000").strip()
    if not re.match(r"^https?://[A-Za-z0-9.\-]+(:\d+)?/?$", endpoint):
        raise ValueError(f"SPARK_MINIO_ENDPOINT is not a valid URL: {endpoint!r} "
                         f"(expected something like http://minio:9000)")
    print(f"[spark_session] MinIO endpoint = {endpoint}  user = {os.getenv('MINIO_ROOT_USER', '')!r}")

    spark = (
        SparkSession.builder.appName(app_name)
        .config("spark.hadoop.fs.s3a.endpoint", endpoint)
        .config("spark.hadoop.fs.s3a.access.key", os.getenv("MINIO_ROOT_USER", ""))
        .config("spark.hadoop.fs.s3a.secret.key", os.getenv("MINIO_ROOT_PASSWORD", ""))
        .config("spark.hadoop.fs.s3a.path.style.access", "true")  # required for MinIO
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled", str(endpoint.startswith("https")).lower())
        .config("spark.sql.session.timeZone", "UTC")               # all timestamps stored in UTC
        .config("spark.sql.sources.partitionOverwriteMode", "dynamic")  # re-run a day = replace only that day
        # --- Iceberg: same REST catalog that Trino uses -------------------------------
        # extensions = Iceberg SQL (MERGE INTO for Gold, CALL ... expire_snapshots)
        .config("spark.sql.extensions", "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions")
        .config(f"spark.sql.catalog.{ICEBERG_CATALOG}", "org.apache.iceberg.spark.SparkCatalog")
        .config(f"spark.sql.catalog.{ICEBERG_CATALOG}.type", "rest")
        .config(f"spark.sql.catalog.{ICEBERG_CATALOG}.uri",
                os.getenv("ICEBERG_REST_URI", "http://iceberg-rest:8181"))
        .config(f"spark.sql.catalog.{ICEBERG_CATALOG}.warehouse",
                os.getenv("ICEBERG_WAREHOUSE", "s3://price-intelligence-lake/iceberg/"))
        # Iceberg writes s3:// paths; let Hadoop's S3A (already set up for MinIO above) handle them
        .config(f"spark.sql.catalog.{ICEBERG_CATALOG}.io-impl", "org.apache.iceberg.hadoop.HadoopFileIO")
        .config("spark.hadoop.fs.s3.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("WARN")
    return spark


def bucket_name() -> str:
    return os.getenv("MINIO_BUCKET_NAME", "price-intelligence-lake")
