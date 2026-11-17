import io
import json
import os
import re
from datetime import datetime, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

# The pipeline runs at 1 AM Cairo time. Partitioning by UTC would put that run
# in yesterday's folder, so the partition date follows the pipeline time zone.
PIPELINE_TZ = ZoneInfo(os.getenv("PIPELINE_TIMEZONE", "Africa/Cairo"))
ALLOWED_SOURCES = {"amazon", "noon"}
CATEGORY_RE = re.compile(r"^[a-z0-9_]+$")


class EmptyScrapeError(ValueError):
    """Raised when a scraper returned nothing, so we never upload an empty file."""


def bronze_partition_date(now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    return now.astimezone(PIPELINE_TZ).strftime("%Y-%m-%d")


def bronze_prefix(source: str, category: str, date_str: str) -> str:
    return f"bronze/{source}/{category}/dt={date_str}/"


def upload_to_bronze(data: list, source: str, minio_client, bucket_name: str,
                     category: str = "mobiles", run_ts: datetime | None = None) -> str:
    """
    Upload one scrape run to Bronze and return the object name.

    Bronze is append-only: every run gets its own file, so running the same
    day twice never overwrites the earlier data.

        bronze/<source>/<category>/dt=YYYY-MM-DD/products_<UTC time>_<id>.json
    """
    if source not in ALLOWED_SOURCES:
        raise ValueError(f"Unknown source '{source}'. Expected one of {sorted(ALLOWED_SOURCES)}")
    if not CATEGORY_RE.match(category or ""):
        raise ValueError(f"Bad category '{category}': use lowercase letters, numbers and '_' only")
    if not data:
        raise EmptyScrapeError(f"[{source}] scraper returned 0 products - nothing uploaded")

    run_ts = run_ts or datetime.now(timezone.utc)
    run_id = f"{run_ts.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}_{uuid4().hex[:8]}"
    date_str = bronze_partition_date(run_ts)
    object_name = f"{bronze_prefix(source, category, date_str)}products_{run_id}.json"

    if not minio_client.bucket_exists(bucket_name):
        minio_client.make_bucket(bucket_name)

    json_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")

    minio_client.put_object(
        bucket_name,
        object_name,
        io.BytesIO(json_bytes),
        length=len(json_bytes),
        content_type="application/json",
        metadata={"record-count": str(len(data)), "run-id": run_id,
                  "source": source, "category": category},
    )
    print(f"[SUCCESS] Uploaded {len(data)} {source}/{category} products to: {bucket_name}/{object_name}")
    return object_name
