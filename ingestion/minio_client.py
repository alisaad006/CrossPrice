"""One place to build the MinIO client and read Bronze settings from .env."""

import os

from dotenv import load_dotenv
from minio import Minio

load_dotenv()


def get_minio_client() -> Minio:
    endpoint = os.getenv("MINIO_ENDPOINT", "localhost:9000")
    # Minio() wants "host:port" without the scheme
    endpoint = endpoint.replace("http://", "").replace("https://", "").rstrip("/")
    secure = os.getenv("MINIO_SECURE", "false").lower() == "true"

    return Minio(
        endpoint,
        access_key=os.getenv("MINIO_ROOT_USER"),
        secret_key=os.getenv("MINIO_ROOT_PASSWORD"),
        secure=secure,
    )


def get_bucket_name() -> str:
    return os.getenv("MINIO_BUCKET_NAME", "price-intelligence-lake")
