import io
import os
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))

pytestmark = pytest.mark.skipif(os.getenv("RUN_MINIO_SMOKE") != "1",
                                reason="set RUN_MINIO_SMOKE=1 to run against MinIO")


def test_minio_roundtrip():
    from ingestion.minio_client import get_bucket_name, get_minio_client

    client = get_minio_client()
    bucket = get_bucket_name()
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)

    data = b'{"hello": "minio"}'
    name = "smoke-test/hello.json"   # outside bronze/ on purpose
    client.put_object(bucket, name, io.BytesIO(data), length=len(data),
                      content_type="application/json")
    response = client.get_object(bucket, name)
    try:
        assert response.read() == data
    finally:
        response.close()
        response.release_conn()
        client.remove_object(bucket, name)
