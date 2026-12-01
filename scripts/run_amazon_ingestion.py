"""
Scrape Amazon.eg for every target in config/scrape_targets.py and upload to Bronze.

A target can have several search terms ("iPhone 17", "iPhone 16 Pro", ...):
their results are merged, de-duplicated by ASIN and uploaded as ONE Bronze file.

    python scripts/run_amazon_ingestion.py                       (the daily targets)
    python scripts/run_amazon_ingestion.py --category laptops    (one category, also non-daily ones)

Optional .env settings:
    AMAZON_TERM_PAUSE=25          seconds to wait between two searches (default 15-25, random)
    AMAZON_SHOW_REJECTED=true     print the titles the phone filter dropped
    AMAZON_DRY_RUN=out.json       scrape and save to that file instead of uploading (to test new searches)
    MIN_PRODUCTS_PER_RUN=5        fewer products than this -> nothing uploaded, exit 1
"""

import os
import random
import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from config.scrape_targets import AMAZON_TARGETS, pick
from ingestion.minio_client import get_bucket_name, get_minio_client
from ingestion.upload_to_minio import upload_to_bronze
from scrapers.amazon_scraper import AmazonBlocked, create_session, scrape_amazon

MIN_PRODUCTS = int(os.getenv("MIN_PRODUCTS_PER_RUN", "1"))
# Two searches in a row with 0 products almost always means Amazon is blocking us:
# stop instead of sending more requests (which makes the block longer).
MAX_EMPTY_IN_A_ROW = 2


def search_terms(target: dict) -> list:
    """[(term, max_pages), ...]; a plain string uses the target's max_pages.
    AMAZON_SKIP_TERMS=iPhone,Galaxy skips searches containing those words (for quick tests)."""
    terms = target.get("search_terms") or [target["search_term"]]
    skip = [w.strip().lower() for w in os.getenv("AMAZON_SKIP_TERMS", "").split(",") if w.strip()]
    out = []
    for t in terms:
        term, pages = (t if isinstance(t, (tuple, list)) else (t, target.get("max_pages")))
        if term and term.strip() and not any(w in term.lower() for w in skip):
            out.append((term.strip(), pages))
    return out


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

    for i, (term, pages) in enumerate(terms):
        if i > 0:
            pause_between_terms()

        try:
            found = scrape_amazon(
                search_term=term,
                category=category,
                only_iphones=target.get("only_iphones", False),
                max_pages=pages,
                session=session,
                brands=target.get("brands"),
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

        # "blocked" = Amazon showed NO results at all; results that the phone filter dropped (only cases) are not a block
        no_results = not found and getattr(scrape_amazon, "last_result_cards", 0) == 0
        empty_in_a_row = empty_in_a_row + 1 if no_results else 0
        if empty_in_a_row >= MAX_EMPTY_IN_A_ROW and i < len(terms) - 1:
            print(f"[AMAZON] {MAX_EMPTY_IN_A_ROW} searches in a row returned nothing - "
                  f"probably blocked. Skipping the remaining {len(terms) - i - 1} searches.")
            break

    print()
    print(f"[AMAZON] {category}: results per search")
    print(f"   {'search':<28}{'found':>7}{'new':>7}")
    for term, found, new in per_term:
        print(f"   {term:<28}{found:>7}{new:>7}")
    print(f"   {'TOTAL unique':<28}{'':>7}{len(merged):>7}")
    if target.get("brands"):
        from scrapers.amazon_scraper import title_brand
        counts = {}
        for p in merged:
            b = title_brand(p.get("title")) or "?"
            counts[b] = counts.get(b, 0) + 1
        print("   per brand: " + ", ".join(f"{b} {n}" for b, n in sorted(counts.items(), key=lambda x: -x[1])))
    print()
    return merged


def main() -> None:
    # Windows consoles/log files default to cp1252: an Arabic title in a print() would crash the run
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    dry_run = os.getenv("AMAZON_DRY_RUN")
    client, bucket = (None, None) if dry_run else (get_minio_client(), get_bucket_name())
    failed = []

    category_arg = sys.argv[sys.argv.index("--category") + 1] if "--category" in sys.argv else None
    targets = pick(AMAZON_TARGETS, category_arg)
    if not targets:
        print(f"No target for category '{category_arg}' in config/scrape_targets.py")
        sys.exit(2)
    for target in targets:
        category = target["category"]
        products = scrape_target(target)
        if dry_run:
            import json
            Path(dry_run).parent.mkdir(parents=True, exist_ok=True)
            Path(dry_run).write_text(json.dumps(products, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"[AMAZON] dry run: {len(products)} products saved to {dry_run} (nothing uploaded)")
            continue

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
