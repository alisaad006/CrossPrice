import os
import sys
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

print(f"--- Checking MinIO Bucket: '{bucket_name}' for date: {today} ---")

# عرض كل الملفات الموجودة داخل فولدر bronze/
objects = client.list_objects(bucket_name, prefix="bronze/", recursive=True)

found_files = 0
for obj in objects:
    found_files += 1
    print(f" File: {obj.object_name} | Size: {obj.size} bytes | Last Modified: {obj.last_modified}")

if found_files == 0:
    print(" No files found in Bronze layer yet!")