"""MinIO Bronze -> shared cleaning -> Silver pipeline for CrossPrice.

Expected environment variables (loaded from the project .env):
MINIO_ENDPOINT, MINIO_ROOT_USER, MINIO_ROOT_PASSWORD, MINIO_BUCKET_NAME

Bronze layout: bronze/<source>/dt=YYYY-MM-DD/products.json
Set BRONZE_PREFIX_TEMPLATE if upload_to_bronze() uses a different layout.

Optional settings:
BRONZE_DATE=YYYY-MM-DD   clean one specific day (default: latest dt= partition)
BRONZE_READ_ALL=true     clean every day found under Bronze (not the default)
SILVER_FORMAT=parquet    parquet (default, agreed format) or json

Silver output: silver/<source>/products.parquet (overwritten every run;
Bronze keeps the history).
"""
import io
import json
import os
import re
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv
from minio import Minio

try:
    from transform.cleaning import clean_records
    from transform.validation import validate_products
except ImportError:  # running from inside transform/ or with it on sys.path
    from cleaning import clean_records
    from validation import validate_products

load_dotenv()


def _env_flag(name: str) -> bool:
    return os.getenv(name, "false").strip().lower() in {"1", "true", "yes"}


def create_minio_client() -> Minio:
    endpoint = os.getenv("MINIO_ENDPOINT")
    access_key = os.getenv("MINIO_ROOT_USER")
    secret_key = os.getenv("MINIO_ROOT_PASSWORD")
    if not all((endpoint, access_key, secret_key)):
        raise RuntimeError(
            "Missing MinIO settings. Set MINIO_ENDPOINT, MINIO_ROOT_USER, "
            "and MINIO_ROOT_PASSWORD in the project .env."
        )
    secure = _env_flag("MINIO_SECURE")
    return Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)


def _bucket_name() -> str:
    bucket = os.getenv("MINIO_BUCKET_NAME")
    if not bucket:
        raise RuntimeError("MINIO_BUCKET_NAME is missing from .env.")
    return bucket


_DT_PATTERN = re.compile(r"(?:^|/)dt=(\d{4}-\d{2}-\d{2})(?:/|$)")


def _select_partition(json_objects: list, source: str) -> tuple[list, str]:
    """Pick which Bronze objects to clean: one day by default, not all history."""
    if _env_flag("BRONZE_READ_ALL"):
        return json_objects, "all dates (BRONZE_READ_ALL)"

    by_date: dict[str, list] = {}
    for obj in json_objects:
        match = _DT_PATTERN.search(obj.object_name)
        if match:
            by_date.setdefault(match.group(1), []).append(obj)

    if not by_date:
        print(f"WARNING: no dt=YYYY-MM-DD partitions under Bronze for '{source}'; "
              "reading all JSON objects.")
        return json_objects, "all objects (no dt= partitions)"

    wanted = os.getenv("BRONZE_DATE") or max(by_date)
    if wanted not in by_date:
        raise FileNotFoundError(
            f"No Bronze data for '{source}' on dt={wanted}. "
            f"Available dates: {', '.join(sorted(by_date))}."
        )
    return by_date[wanted], f"dt={wanted}"


def read_bronze(
    minio_client: Minio,
    bucket_name: str,
    source: str,
) -> list[dict[str, Any]]:
    """Read JSON records from Bronze for one source and one day.

    Default prefix is bronze/<source>/. The day is the latest dt= partition,
    or BRONZE_DATE if set (BRONZE_READ_ALL=true reads every day).
    """
    prefix_template = os.getenv("BRONZE_PREFIX_TEMPLATE", "bronze/{source}/")
    prefix = prefix_template.format(source=source).lstrip("/")
    objects = list(minio_client.list_objects(bucket_name, prefix=prefix, recursive=True))
    json_objects = [obj for obj in objects if obj.object_name.lower().endswith(".json")]
    if not json_objects:
        raise FileNotFoundError(
            f"No JSON objects found in bucket '{bucket_name}' under prefix '{prefix}'. "
            "Check upload_to_bronze() object naming and BRONZE_PREFIX_TEMPLATE."
        )

    json_objects, scope = _select_partition(json_objects, source)

    records: list[dict[str, Any]] = []
    for obj in json_objects:
        response = minio_client.get_object(bucket_name, obj.object_name)
        try:
            payload = json.loads(response.read().decode("utf-8"))
        finally:
            response.close()
            response.release_conn()

        if isinstance(payload, list):
            batch = payload
        elif isinstance(payload, dict):
            # Accept a single product record or a wrapper containing records.
            if isinstance(payload.get("data"), list):
                batch = payload["data"]
            elif isinstance(payload.get("products"), list):
                batch = payload["products"]
            else:
                batch = [payload]
        else:
            raise ValueError(f"Unsupported JSON structure in Bronze object: {obj.object_name}")

        for record in batch:
            if isinstance(record, dict):
                records.append(record)
            else:
                raise ValueError(
                    f"Non-object product found in Bronze object: {obj.object_name}"
                )

    print(f"Read {len(records)} records from {len(json_objects)} Bronze JSON object(s) "
          f"for source '{source}' [{scope}].")
    return records


def _put_object(
    minio_client: Minio,
    bucket_name: str,
    object_name: str,
    payload: bytes,
    content_type: str,
) -> None:
    minio_client.put_object(
        bucket_name,
        object_name,
        io.BytesIO(payload),
        length=len(payload),
        content_type=content_type,
    )


def _put_json(
    minio_client: Minio,
    bucket_name: str,
    object_name: str,
    data: Any,
) -> None:
    encoded = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    _put_object(minio_client, bucket_name, object_name, encoded, "application/json")


def _to_parquet_bytes(data: list[dict[str, Any]]) -> bytes:
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise RuntimeError(
            "pyarrow is required for Parquet output. Run: pip install pyarrow "
            "(or set SILVER_FORMAT=json)."
        ) from exc

    # Explicit schema so empty/None columns never get a wrong inferred type.
    schema = pa.schema([
        ("title", pa.string()),
        ("price", pa.float64()),
        ("currency", pa.string()),
        ("url", pa.string()),
        ("source", pa.string()),
        ("scraped_at", pa.string()),
        ("availability", pa.string()),
        ("rating", pa.float64()),
        ("image_url", pa.string()),
        ("brand", pa.string()),
        ("model", pa.string()),
        ("storage", pa.string()),
        ("color", pa.string()),
        ("quality_flags", pa.list_(pa.string())),
        ("sim_type", pa.string()),
        ("version", pa.string()),
    ])
    buffer = io.BytesIO()
    pq.write_table(pa.Table.from_pylist(data, schema=schema), buffer, compression="snappy")
    return buffer.getvalue()


def upload_to_silver(
    data: list[dict[str, Any]],
    source: str,
    minio_client: Minio,
    bucket_name: str,
) -> str | None:
    """Upload cleaned, validated records to silver/<source>/products.<format>.

    The object is overwritten on every run (latest snapshot). If there are no
    valid records nothing is written, so a bad run never wipes the old Silver.
    """
    if not data:
        print(f"WARNING: no valid records for '{source}'. Silver was NOT overwritten.")
        return None

    fmt = os.getenv("SILVER_FORMAT", "parquet").strip().lower()
    if fmt not in {"parquet", "json"}:
        raise ValueError("SILVER_FORMAT must be 'parquet' or 'json'.")

    silver_prefix = os.getenv("SILVER_PREFIX_TEMPLATE", "silver/{source}/").format(
        source=source
    ).strip("/")
    object_name = f"{silver_prefix}/products.{fmt}"

    if fmt == "parquet":
        _put_object(minio_client, bucket_name, object_name,
                    _to_parquet_bytes(data), "application/octet-stream")
    else:
        _put_json(minio_client, bucket_name, object_name, data)

    print(f"Uploaded {len(data)} valid cleaned records to s3://{bucket_name}/{object_name}")
    return object_name


def upload_quarantine(
    data: list[dict[str, Any]],
    source: str,
    minio_client: Minio,
    bucket_name: str,
) -> str | None:
    """Store rejected records separately so validation never silently drops data."""
    if not data:
        return None
    prefix = os.getenv("QUARANTINE_PREFIX_TEMPLATE", "quarantine/{source}/").format(
        source=source
    ).strip("/")
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    object_name = f"{prefix}/rejected_{timestamp}.json"
    _put_json(minio_client, bucket_name, object_name, data)
    print(f"Uploaded {len(data)} rejected records to s3://{bucket_name}/{object_name}")
    return object_name


def run_pipeline(source: str) -> dict[str, Any]:
    if source not in {"amazon", "noon"}:
        raise ValueError("source must be 'amazon' or 'noon'")

    client = create_minio_client()
    bucket = _bucket_name()
    if not client.bucket_exists(bucket):
        raise RuntimeError(
            f"MinIO bucket '{bucket}' does not exist. Create it or correct MINIO_BUCKET_NAME."
        )

    bronze_records = read_bronze(client, bucket, source)
    cleaned = clean_records(bronze_records)
    valid, rejected = validate_products(cleaned)

    # Keep rejected rows available for investigation; only valid rows go to Silver.
    quarantine_object = upload_quarantine(rejected, source, client, bucket)
    silver_object = upload_to_silver(valid, source, client, bucket)

    summary = {
        "source": source,
        "bronze_records": len(bronze_records),
        "cleaned_records": len(cleaned),
        "valid_records": len(valid),
        "quarantined_records": len(rejected),
        "silver_object": silver_object,
        "quarantine_object": quarantine_object,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary