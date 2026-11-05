import argparse
import importlib
import json
import os
import sys
import uuid
from datetime import UTC, datetime

import boto3
from dotenv import load_dotenv

from scrapers.errors import ScrapeIncomplete

load_dotenv()


def s3():
    return boto3.client(
        "s3",
        endpoint_url=os.getenv("S3_ENDPOINT", "http://localhost:9000"),
        aws_access_key_id=os.environ["MINIO_ROOT_USER"],
        aws_secret_access_key=os.environ["MINIO_ROOT_PASSWORD"],
        region_name="us-east-1",
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("source")
    p.add_argument("--max-pages", type=int)
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    mod = importlib.import_module(f"scrapers.sources.{args.source}")
    run_id = uuid.uuid4().hex
    started = datetime.now(UTC)
    records, status, error = [], "complete", None

    try:
        for rec in mod.scrape(args.max_pages):
            if not rec.get("item_id"):
                continue
            records.append(
                {
                    **rec,
                    "source": mod.SOURCE,
                    "run_id": run_id,
                    "run_started_at": started.isoformat(),
                }
            )
    except ScrapeIncomplete as e:
        status, error = "failed", str(e)
    except Exception as e:  # noqa: BLE001 - record unexpected failures too
        status, error = "failed", f"{type(e).__name__}: {e}"

    # An empty successful scrape is almost always a markup/filtering problem.
    # Treat it as a failure so stale prices are not silently treated as fresh.
    if status == "complete" and not records:
        status, error = "failed", "scrape returned no records"

    print(f"{status}: {len(records)} records" + (f" ({error})" if error else ""))
    if args.dry_run:
        print(json.dumps(records[:3], ensure_ascii=False, indent=2, default=str))
        if status == "failed":
            sys.exit(1)
        return

    client = s3()
    base = f"{mod.SOURCE}/{mod.DATASET}"
    data_key = f"{base}/dt={started:%Y-%m-%d}/run_{run_id}.jsonl"
    if status == "complete":  # data first
        body = "\n".join(
            json.dumps(r, ensure_ascii=False, default=str) for r in records
        )
        client.put_object(
            Bucket="raw",
            Body=body.encode("utf-8"),
            Key=data_key,
            ContentType="application/x-ndjson",
        )
    manifest = {
        "run_id": run_id,
        "status": status,
        "item_count": len(records),
        "source": mod.SOURCE,
        "dataset": mod.DATASET,
        "data_key": data_key if status == "complete" else None,
        "started_at": started.isoformat(),
        "finished_at": datetime.now(UTC).isoformat(),
        "error": error,
    }
    client.put_object(
        Bucket="raw",
        Body=json.dumps(manifest).encode(),  # manifest last
        Key=f"_runs/{base}/run_{run_id}.json",
        ContentType="application/json",
    )
    if status == "failed":
        sys.exit(1)  # lets run_pipeline.ps1 stop


if __name__ == "__main__":
    main()
