import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
from minio import Minio

from scrapers.noon_scraper import run_noon_scraper
from ingestion.upload_to_minio import upload_to_bronze

load_dotenv()

client = Minio(
    os.getenv("MINIO_ENDPOINT"),
    access_key=os.getenv("MINIO_ROOT_USER"),
    secret_key=os.getenv("MINIO_ROOT_PASSWORD"),
    secure=False
)

noon_products = run_noon_scraper()

upload_to_bronze(
    data=noon_products,
    source="noon",
    minio_client=client,
    bucket_name=os.getenv("MINIO_BUCKET_NAME")
)