import os
import sys
import json
from pathlib import Path
from datetime import datetime, timezone

sys.path.append(str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
from minio import Minio

load_dotenv()

client = Minio(
    os.getenv("MINIO_ENDPOINT"),
    access_key=os.getenv("MINIO_ROOT_USER"),
    secret_key=os.getenv("MINIO_ROOT_PASSWORD"),
    secure=False
)

bucket_name = os.getenv("MINIO_BUCKET_NAME")
today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

def fetch_json_from_bronze(source: str):
    object_name = f"bronze/{source}/dt={today}/products.json"
    response = client.get_object(bucket_name, object_name)
    data = json.loads(response.read().decode("utf-8"))
    response.close()
    response.release_conn()
    return data

try:
    amazon_data = fetch_json_from_bronze("amazon")
    noon_data = fetch_json_from_bronze("noon")
except Exception as e:
    print(f"Error fetching raw data from MinIO: {e}")
    sys.exit(1)

if not amazon_data or not noon_data:
    print("ERROR: One or both sources returned empty data. Run ingestion first.")
    sys.exit(1)

amazon_sample = amazon_data[0]
noon_sample = noon_data[0]

required_keys = ["title", "price", "currency", "url", "source", "rating", "availability", "scraped_at", "image_url"]

print("=" * 55)
print("DATA SCHEMA & KEYS COMPARISON")

print(f"Amazon Keys ({len(amazon_sample)} fields): {list(amazon_sample.keys())}")
print(f"Noon Keys ({len(noon_sample)} fields): {list(noon_sample.keys())}")

has_error = False
for key in required_keys:
    amz_has = key in amazon_sample
    noon_has = key in noon_sample

    if amz_has and noon_has:
        print(f"Key '{key}': Present in both")
    else:
        has_error = True
        missing = []
        if not amz_has: missing.append("Amazon")
        if not noon_has: missing.append("Noon")
        print(f"Key '{key}': MISSING in {', '.join(missing)}")

print("-" * 55)

amz_source = amazon_sample.get("source")
noon_source = noon_sample.get("source")

print(f"Amazon 'source' value: '{amz_source}'")
print(f"Noon 'source' value  : '{noon_source}'")

if amz_source != "amazon":
    print("Warning: Amazon source value should strictly be 'amazon'")
    has_error = True

if noon_source != "noon":
    print("Warning: Noon source value should strictly be 'noon'")
    has_error = True

print("=" * 55)

if not has_error:
    print("PERFECT! SCHEMAS ARE 100% MATCHED.")
else:
    print("SCHEMA MISMATCH DETECTED! Fix scrapers first.")