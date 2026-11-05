import json
import os
from datetime import datetime

import boto3

from spark.session import get_spark

spark = get_spark("bronze_load")
s3 = boto3.client(
    "s3", endpoint_url=os.environ["S3_ENDPOINT"], region_name=os.environ["AWS_REGION"]
)  # keys come from AWS_* env vars

loaded = {
    r.run_id
    for r in spark.sql(
        "SELECT DISTINCT run_id FROM ice.bronze.scrape_records"
    ).collect()
}

rows = []
for page in s3.get_paginator("list_objects_v2").paginate(Bucket="raw", Prefix="_runs/"):
    for obj in page.get("Contents", []):
        m = json.loads(s3.get_object(Bucket="raw", Key=obj["Key"])["Body"].read())
        if m["status"] != "complete" or m["run_id"] in loaded:
            continue
        body = (
            s3.get_object(Bucket="raw", Key=m["data_key"])["Body"]
            .read()
            .decode("utf-8")
        )
        started = datetime.fromisoformat(m["started_at"])
        for line in body.splitlines():
            if line.strip():
                rows.append(
                    (
                        m["source"],
                        m["dataset"],
                        m["run_id"],
                        started,
                        m["data_key"],
                        line,
                    )
                )

if not rows:
    print("No new runs.")
else:
    df = spark.createDataFrame(
        rows,
        "source string, dataset string, run_id string, "
        "run_started_at timestamp, source_file string, payload string",
    )
    df.createOrReplaceTempView("incoming")
    spark.sql("""INSERT INTO ice.bronze.scrape_records
                 SELECT source, dataset, run_id, run_started_at, source_file,
                        current_timestamp() AS ingested_at, payload FROM incoming""")
    print(f"Loaded {len(rows)} records.")
