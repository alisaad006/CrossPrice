import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from ingestion.minio_client import get_bucket_name, get_minio_client
from ingestion.upload_to_minio import bronze_partition_date

client = get_minio_client()
bucket_name = get_bucket_name()
today = bronze_partition_date()

print(f"--- Checking MinIO Bucket: '{bucket_name}' (today = {today}) ---")

if not client.bucket_exists(bucket_name):
    print(f" Bucket '{bucket_name}' does not exist yet!")
    sys.exit(1)

# عرض كل الملفات الموجودة داخل فولدر bronze/
found_files = 0
for obj in client.list_objects(bucket_name, prefix="bronze/", recursive=True):
    found_files += 1
    stat = client.stat_object(bucket_name, obj.object_name)
    records = stat.metadata.get("x-amz-meta-record-count", "?")
    marker = "  <- today" if f"/dt={today}/" in obj.object_name else ""
    print(f" File: {obj.object_name} | Records: {records} | Size: {obj.size} bytes"
          f" | Last Modified: {obj.last_modified}{marker}")

if found_files == 0:
    print(" No files found in Bronze layer yet!")
