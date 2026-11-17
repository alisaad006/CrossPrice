import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from config.scrape_targets import AMAZON_TARGETS
from ingestion.minio_client import get_bucket_name, get_minio_client
from ingestion.upload_to_minio import upload_to_bronze
from scrapers.amazon_scraper import scrape_amazon

MIN_PRODUCTS = int(os.getenv("MIN_PRODUCTS_PER_RUN", "1"))


def main() -> None:
    client, bucket = get_minio_client(), get_bucket_name()
    failed = []

    for target in AMAZON_TARGETS:
        category = target["category"]
        products = scrape_amazon(
            search_term=target["search_term"],
            category=category,
            only_iphones=target.get("only_iphones", False),
            max_pages=target.get("max_pages"),
        )

        # Never upload an empty/broken run; one failed target doesn't stop the others.
        if len(products) < MIN_PRODUCTS:
            print(f"[AMAZON ERROR] {category}: got {len(products)} products (minimum {MIN_PRODUCTS}). Nothing uploaded.")
            failed.append(category)
            continue

        upload_to_bronze(data=products, source="amazon", category=category,
                         minio_client=client, bucket_name=bucket)

    # Exit code 1 lets Airflow mark the task as failed
    if failed:
        print(f"[AMAZON] Failed targets: {failed}")
        sys.exit(1)


if __name__ == "__main__":
    main()
