"""Read Bronze JSON files from MinIO into one Spark DataFrame."""

from pyspark.sql import DataFrame, SparkSession
from pyspark.sql import functions as F
from pyspark.sql.utils import AnalysisException

SOURCES = ("amazon", "noon")


def read_bronze(spark: SparkSession, bronze_base: str, category: str,
                date: str | None = None, sources=SOURCES) -> DataFrame:
    """
    bronze_base: e.g. "s3a://price-intelligence-lake/bronze"
    date: "YYYY-MM-DD" for one day, or None for the full history.

    Each source is read on its own (Spark can't treat two root folders as one
    partitioned table), then the results are combined.
    """
    frames = []
    for source in sources:
        path = f"{bronze_base}/{source}/{category}/"
        try:
            df = (
                spark.read
                .option("multiLine", True)            # each file is one JSON array
                .option("primitivesAsString", True)   # keep raw text; old files had numbers
                .json(path)
                .withColumn("source_file", F.col("_metadata.file_path"))
            )
        except AnalysisException as exc:
            if "PATH_NOT_FOUND" in str(exc) or "Path does not exist" in str(exc):
                print(f"[WARN] no Bronze data for {source}/{category}: {path}")
                continue
            raise

        if date:
            # dt comes from the dt=YYYY-MM-DD folder name; this filter only reads that folder
            df = df.filter(F.col("dt") == F.lit(date).cast("date"))
        frames.append(df)

    if not frames:
        raise SystemExit(f"No Bronze data found under {bronze_base} for category '{category}'")

    result = frames[0]
    for df in frames[1:]:
        result = result.unionByName(df, allowMissingColumns=True)
    return result
