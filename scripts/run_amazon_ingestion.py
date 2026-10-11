import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv
from minio import Minio

from scrapers.amazon_scraper import scrape_amazon
from ingestion.upload_to_minio import upload_to_bronze

load_dotenv()

client = Minio(
    os.getenv("MINIO_ENDPOINT"),
    access_key=os.getenv("MINIO_ROOT_USER"),
    secret_key=os.getenv("MINIO_ROOT_PASSWORD"),
    secure=False
)

amazon_products = scrape_amazon()

upload_to_bronze(
    data=amazon_products,
    source="amazon",
    minio_client=client,
    bucket_name=os.getenv("MINIO_BUCKET_NAME")
)