"""MinIO Bronze -> shared cleaning -> Silver pipeline for CrossPrice.

Expected environment variables (loaded from the project .env):
MINIO_ENDPOINT, MINIO_ROOT_USER, MINIO_ROOT_PASSWORD, MINIO_BUCKET_NAME

Default Bronze object layout: bronze/<source>/.../*.json
Set BRONZE_PREFIX_TEMPLATE if the existing upload_to_bronze() uses a different layout.
"""
import io
import json
import os
from datetime import datetime, timezone
from typing import Any

from dotenv import load_dotenv
from minio import Minio

from cleaning import clean_records
from validation import validate_products

load_dotenv()


def create_minio_client() -> Minio:
    endpoint = os.getenv("MINIO_ENDPOINT")
    access_key = os.getenv("MINIO_ROOT_USER")
    secret_key = os.getenv("MINIO_ROOT_PASSWORD")
    if not all((endpoint, access_key, secret_key)):
        raise RuntimeError(
            "Missing MinIO settings. Set MINIO_ENDPOINT, MINIO_ROOT_USER, "
            "and MINIO_ROOT_PASSWORD in the project .env."
        )
    secure = os.getenv("MINIO_SECURE", "false").strip().lower() in {"1", "true", "yes"}
    return Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure)


def _bucket_name() -> str:
    bucket = os.getenv("MINIO_BUCKET_NAME")
    if not bucket:
        raise RuntimeError("MINIO_BUCKET_NAME is missing from .env.")
    return bucket


def read_bronze(
    minio_client: Minio,
    bucket_name: str,
    source: str,
) -> list[dict[str, Any]]:
    """Read JSON records from Bronze objects for one source.

    Default prefix is bronze/<source>/. If the current project writes objects
    elsewhere, set BRONZE_PREFIX_TEMPLATE, e.g. 'bronze/{source}/'.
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
          f"for source '{source}'.")
    return records


def _put_json(
    minio_client: Minio,
    bucket_name: str,
    object_name: str,
    data: Any,
) -> None:
    encoded = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    minio_client.put_object(
        bucket_name,
        object_name,
        io.BytesIO(encoded),
        length=len(encoded),
        content_type="application/json",
    )


def upload_to_silver(
    data: list[dict[str, Any]],
    source: str,
    minio_client: Minio,
    bucket_name: str,
) -> str:
    """Upload cleaned, validated records to silver/<source>/... JSON."""
    silver_prefix = os.getenv("SILVER_PREFIX_TEMPLATE", "silver/{source}/").format(
        source=source
    ).strip("/")
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    object_name = f"{silver_prefix}/cleaned_{timestamp}.json"
    _put_json(minio_client, bucket_name, object_name, data)
    print(f"Uploaded {len(data)} valid cleaned records to s3://{bucket_name}/{object_name}")
    return object_name


def upload_quarantine(
    data: list[dict[str, Any]],
    source: str,
    minio_client: Minio,
    bucket_name: str,
) -> str | None:
    """Store rejected raw records separately so validation never silently drops data."""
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
