import json
import io
from datetime import datetime, timezone

def upload_to_bronze(data: list, source: str, minio_client, bucket_name: str):
    if not minio_client.bucket_exists(bucket_name):
        minio_client.make_bucket(bucket_name)
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    object_name = f"bronze/{source}/dt={date_str}/products.json"

    json_bytes = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
    json_stream = io.BytesIO(json_bytes)

    minio_client.put_object(
        bucket_name,
        object_name,
        json_stream,
        length=len(json_bytes),
        content_type="application/json"
    )
    print(f"[SUCCESS] Upladed {source} data to: {bucket_name}/{object_name}")