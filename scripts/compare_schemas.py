import json
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from ingestion.minio_client import get_bucket_name, get_minio_client
from ingestion.upload_to_minio import bronze_partition_date, bronze_prefix

client = get_minio_client()
bucket_name = get_bucket_name()
# usage: python scripts/compare_schemas.py [category] [YYYY-MM-DD]
category = sys.argv[1] if len(sys.argv) > 1 else "mobiles"
today = sys.argv[2] if len(sys.argv) > 2 else bronze_partition_date()

REQUIRED_KEYS = [
    "title", "price", "currency", "url", "source", "category", "source_product_id",
    "rating", "availability", "scraped_at", "image_url",
]


def fetch_latest_from_bronze(source: str):
    """Each run is its own file now, so read the newest file of the day."""
    prefix = bronze_prefix(source, category, today)
    objects = [o for o in client.list_objects(bucket_name, prefix=prefix, recursive=True)
               if o.object_name.endswith(".json")]
    if not objects:
        raise FileNotFoundError(f"No Bronze files under {bucket_name}/{prefix}")
    latest = max(objects, key=lambda o: o.object_name)
    response = client.get_object(bucket_name, latest.object_name)
    try:
        data = json.loads(response.read().decode("utf-8"))
    finally:
        response.close()
        response.release_conn()
    print(f"{source}: {latest.object_name} ({len(data)} records)")
    return data


def type_names(records, key):
    return sorted({type(r.get(key)).__name__ for r in records if r.get(key) is not None})


try:
    amazon_data = fetch_latest_from_bronze("amazon")
    noon_data = fetch_latest_from_bronze("noon")
except Exception as e:
    print(f"Error fetching raw data from MinIO: {e}")
    sys.exit(1)

if not amazon_data or not noon_data:
    print("One of the sources is empty.")
    sys.exit(1)

print("=" * 55)
print(f"DATA SCHEMA & KEYS COMPARISON  (category={category}, dt={today})")
print(f"Amazon keys: {sorted(amazon_data[0].keys())}")
print(f"Noon keys  : {sorted(noon_data[0].keys())}")
print("-" * 55)

has_error = False
for key in REQUIRED_KEYS:
    amz_has = all(key in r for r in amazon_data)
    noon_has = all(key in r for r in noon_data)
    if not (amz_has and noon_has):
        has_error = True
        missing = [name for name, ok in (("Amazon", amz_has), ("Noon", noon_has)) if not ok]
        print(f"Key '{key}': MISSING in {', '.join(missing)}")
        continue

    amz_types, noon_types = type_names(amazon_data, key), type_names(noon_data, key)
    if amz_types and noon_types and amz_types != noon_types:
        has_error = True
        print(f"Key '{key}': TYPE MISMATCH  Amazon={amz_types}  Noon={noon_types}")
    else:
        null_amz = sum(r.get(key) in (None, "") for r in amazon_data)
        null_noon = sum(r.get(key) in (None, "") for r in noon_data)
        print(f"Key '{key}': OK  (empty: Amazon {null_amz}/{len(amazon_data)}, Noon {null_noon}/{len(noon_data)})")

print("-" * 55)
for name, records, expected in (("Amazon", amazon_data, "amazon"), ("Noon", noon_data, "noon")):
    bad = {r.get("source") for r in records} - {expected}
    if bad:
        has_error = True
        print(f"Warning: {name} 'source' should strictly be '{expected}', found {bad}")

    bad_cat = {r.get("category") for r in records} - {category}
    if bad_cat:
        has_error = True
        print(f"Warning: {name} 'category' should be '{category}', found {bad_cat}")

    no_tz = [r.get("scraped_at") for r in records
             if not str(r.get("scraped_at", "")).endswith(("Z", "+00:00"))]
    if no_tz:
        has_error = True
        print(f"Warning: {name} has {len(no_tz)} scraped_at values not in UTC, e.g. {no_tz[0]}")

print("=" * 55)
print("PERFECT! SCHEMAS ARE 100% MATCHED." if not has_error else "SCHEMA MISMATCH DETECTED! Fix scrapers first.")
sys.exit(1 if has_error else 0)
