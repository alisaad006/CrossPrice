"""
Scrape Amazon.eg for every target in config/scrape_targets.py and upload to Bronze.

A target can have several search terms ("iPhone 17", "iPhone 16 Pro", ...):
their results are merged, de-duplicated by ASIN and uploaded as ONE Bronze file.

    python scripts/run_amazon_ingestion.py

Optional .env settings:
    AMAZON_TERM_PAUSE=25          seconds to wait between two searches (default 15-25, random)
    AMAZON_SHOW_REJECTED=true     print the titles the iPhone filter dropped
    MIN_PRODUCTS_PER_RUN=5        fewer products than this -> nothing uploaded, exit 1
"""

import os
import random
import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from config.scrape_targets import AMAZON_TARGETS
from ingestion.minio_client import get_bucket_name, get_minio_client
from ingestion.upload_to_minio import upload_to_bronze
from scrapers.amazon_scraper import AmazonBlocked, create_session, scrape_amazon

MIN_PRODUCTS = int(os.getenv("MIN_PRODUCTS_PER_RUN", "1"))
# Two searches in a row with 0 products almost always means Amazon is blocking us:
# stop instead of sending more requests (which makes the block longer).
MAX_EMPTY_IN_A_ROW = 2


def search_terms(target: dict) -> list:
    terms = target.get("search_terms") or [target["search_term"]]
    return [t for t in terms if t and t.strip()]


def pause_between_terms() -> None:
    fixed = os.getenv("AMAZON_TERM_PAUSE")
    seconds = float(fixed) if fixed else random.uniform(15, 25)
    print(f"[AMAZON] waiting {seconds:.0f}s before the next search...")
    time.sleep(seconds)


def scrape_target(target: dict) -> list:
    category = target["category"]
    terms = search_terms(target)
    merged, seen = [], set()
    per_term = []
    empty_in_a_row = 0
    session = create_session()   # one "visitor" for all searches (shared cookies)

    for i, term in enumerate(terms):
        if i > 0:
            pause_between_terms()

        try:
            found = scrape_amazon(
                search_term=term,
                category=category,
                only_iphones=target.get("only_iphones", False),
                max_pages=target.get("max_pages"),
                session=session,
            )
        except AmazonBlocked:
            # Bot check: stop at once (more requests only make it worse).
            # Whatever was collected before is still uploaded if it is enough.
            print(f"[AMAZON] blocked by Amazon's bot check at '{term}'. "
                  f"Skipping the remaining {len(terms) - i - 1} searches; retry in 1-2 hours.")
            per_term.append((term + " (blocked)", 0, 0))
            break

        new = 0
        for product in found:
            key = product.get("source_product_id") or product.get("url")
            if key in seen:
                continue
            seen.add(key)
            merged.append(product)
            new += 1
        per_term.append((term, len(found), new))

        empty_in_a_row = empty_in_a_row + 1 if not found else 0
        if empty_in_a_row >= MAX_EMPTY_IN_A_ROW and i < len(terms) - 1:
            print(f"[AMAZON] {MAX_EMPTY_IN_A_ROW} searches in a row returned nothing - "
                  f"probably blocked. Skipping the remaining {len(terms) - i - 1} searches.")
            break

    print()
    print(f"[AMAZON] {category}: results per search")
    print(f"   {'search':<22}{'found':>7}{'new':>7}")
    for term, found, new in per_term:
        print(f"   {term:<22}{found:>7}{new:>7}")
    print(f"   {'TOTAL unique':<22}{'':>7}{len(merged):>7}")
    print()
    return merged


def main() -> None:
    client, bucket = get_minio_client(), get_bucket_name()
    failed = []

    for target in AMAZON_TARGETS:
        category = target["category"]
        products = scrape_target(target)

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
