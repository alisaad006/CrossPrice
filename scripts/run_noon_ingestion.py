import os
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from config.scrape_targets import NOON_TARGETS, pick
from ingestion.minio_client import get_bucket_name, get_minio_client
from ingestion.upload_to_minio import upload_to_bronze
from scrapers.noon_scraper import run_noon_target

MIN_PRODUCTS = int(os.getenv("MIN_PRODUCTS_PER_RUN", "1"))


def main() -> None:
    # Windows consoles/log files default to cp1252: an Arabic title in a print() would crash the run
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    """Every target: all its brand pages with one browser, uploaded as ONE Bronze file.
    NOON_DRY_RUN=out.json saves to that file instead of uploading (to test new pages)."""
    dry_run = os.getenv("NOON_DRY_RUN")
    client, bucket = (None, None) if dry_run else (get_minio_client(), get_bucket_name())
    failed = []

    category_arg = sys.argv[sys.argv.index("--category") + 1] if "--category" in sys.argv else None
    targets = pick(NOON_TARGETS, category_arg)
    if not targets:
        print(f"No target for category '{category_arg}' in config/scrape_targets.py")
        sys.exit(2)
    for target in targets:
        category = target["category"]
        products = run_noon_target(target)
        if dry_run:
            import json
            Path(dry_run).parent.mkdir(parents=True, exist_ok=True)
            Path(dry_run).write_text(json.dumps(products, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"[NOON] dry run: {len(products)} products saved to {dry_run} (nothing uploaded)")
            continue

        # Never upload an empty/broken run; one failed target doesn't stop the others.
        if len(products) < MIN_PRODUCTS:
            print(f"[NOON ERROR] {category}: got {len(products)} products (minimum {MIN_PRODUCTS}). Nothing uploaded.")
            failed.append(category)
            continue

        upload_to_bronze(data=products, source="noon", category=category,
                         minio_client=client, bucket_name=bucket)

    # Exit code 1 lets Airflow mark the task as failed
    if failed:
        print(f"[NOON] Failed targets: {failed}")
        sys.exit(1)


if __name__ == "__main__":
    main()
