"""CrossPrice daily pipeline: scrape both stores -> Bronze -> Silver -> Gold -> API check.

Runs every day at 07:30 Cairo time inside the `airflow` container (docker-compose).
  - Amazon is scraped here (plain HTTP requests) and uploaded to Bronze in MinIO.
  - Noon is scraped on Windows by a scheduled task at 07:00 (real Chrome; Noon refuses
    headless Chrome): scripts/schedule_noon_scraper.ps1. Here we only wait for its Bronze file.
  - Spark steps run in the crossprice-spark container through scripts/run_spark_job.sh
    (the same script you run by hand), using the Docker socket.
  - If one store fails, the other store's data still goes through to Gold, but the run is
    marked failed (task all_stores_ok) so a missing store is visible in the UI.

Laptops (since 2 Dec 2026) run in their own branch after the phones are in Gold: Amazon laptops are
scraped after Amazon phones, the Windows Noon task scrapes laptops after phones, then Silver and Gold for
category laptops (Gold namespace gold_laptops). A laptop failure never blocks or changes the phones; it
fails the leaf task laptops_ok, so it is visible in the UI.

Live website (11 Dec 2026): after both Gold branches, publish_supabase copies the Gold serving tables to Supabase
(Postgres), which the live API on Vercel reads (docs/live_site.md). Skipped while SUPABASE_DB_URL is not in .env.

Rebuild an older day without scraping: Trigger DAG w/ config -> {"date": "2026-11-19", "scrape": false}
UI: http://localhost:8088
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pendulum
from airflow.providers.standard.operators.bash import BashOperator
from airflow.providers.standard.sensors.python import PythonSensor
from airflow.sdk import DAG, Param

ROOT = "/opt/crossprice"
SKIP = 99  # exit code that marks a task as skipped
DATE_ARG = "{% if params.date %} --date {{ params.date }}{% endif %}"
SKIP_IF_NO_SCRAPE = f"{{% if not params.scrape %}}echo 'scrape=false: skipped'; exit {SKIP}; {{% endif %}}"


def noon_bronze_ready(date: str = "", scrape="True", category: str = "mobiles") -> bool:
    """True when the Windows task has uploaded today's Noon file of `category` to Bronze (or scraping is off)."""
    if str(scrape).strip().lower() == "false":   # templated params arrive as text
        return True
    from ingestion.minio_client import get_bucket_name, get_minio_client
    day = date or datetime.now(ZoneInfo("Africa/Cairo")).date().isoformat()
    prefix = f"bronze/noon/{category}/dt={day}/"
    found = any(True for _ in get_minio_client().list_objects(get_bucket_name(), prefix=prefix))
    print(f"[NOON] {prefix}: {'found' if found else 'not there yet'}")
    return found

with DAG(
    dag_id="crossprice_daily",
    description="Scrape Amazon.eg + Noon, then Bronze -> Silver -> Gold",
    schedule="30 7 * * *",
    start_date=pendulum.datetime(2026, 11, 20, tz="Africa/Cairo"),
    catchup=False,
    max_active_runs=1,
    default_args={"retries": 1, "retry_delay": timedelta(minutes=15), "owner": "crossprice"},
    params={
        "date": Param("", type="string", description="YYYY-MM-DD to process; empty = today (Cairo)"),
        "scrape": Param(True, type="boolean", description="false = only rebuild Silver/Gold"),
    },
    tags=["crossprice"],
) as dag:
    scrape_amazon = BashOperator(
        task_id="scrape_amazon",
        bash_command=f"{SKIP_IF_NO_SCRAPE}cd {ROOT} && python scripts/run_amazon_ingestion.py --category mobiles",
        skip_on_exit_code=SKIP,
        retry_delay=timedelta(minutes=30),   # a bot check lasts a while; don't hammer Amazon
        execution_timeout=timedelta(minutes=45),
    )
    wait_noon_bronze = PythonSensor(
        task_id="wait_noon_bronze",
        python_callable=noon_bronze_ready,
        op_kwargs={"date": "{{ params.date }}", "scrape": "{{ params.scrape }}"},
        mode="reschedule",                     # frees the worker between checks
        poke_interval=5 * 60,
        timeout=8 * 60 * 60,                   # Noon runs when the PC is on (can be the afternoon); reschedule mode holds no slot while waiting
        retries=3,                             # MinIO may still be starting right after the PC wakes up
        retry_delay=timedelta(minutes=2),
    )
    bronze_to_silver = BashOperator(
        task_id="bronze_to_silver",
        bash_command=f"bash {ROOT}/scripts/run_spark_job.sh spark_jobs/bronze_to_silver.py{DATE_ARG}",
        trigger_rule="all_done",              # one store failing must not block the other
        execution_timeout=timedelta(minutes=30),
    )
    silver_to_gold = BashOperator(
        task_id="silver_to_gold",
        bash_command=f"bash {ROOT}/scripts/run_spark_job.sh spark_jobs/silver_to_gold.py{DATE_ARG}",
        execution_timeout=timedelta(minutes=30),
    )
    check_api = BashOperator(
        task_id="check_api",
        bash_command="curl -fsS --retry 3 --retry-delay 10 http://crossprice-api:8000/api/health",
        retries=0,
    )

    all_stores_ok = BashOperator(
        task_id="all_stores_ok",
        bash_command="echo 'both stores scraped and Gold is up to date'",
        retries=0,                             # default trigger rule: fails the run if any store failed
    )

    [scrape_amazon, wait_noon_bronze] >> bronze_to_silver >> silver_to_gold >> check_api
    [scrape_amazon, wait_noon_bronze, check_api] >> all_stores_ok

    # ---------------------------------------------------------------- laptops (own branch, after the phones)
    LAPTOPS = " --category laptops"
    scrape_amazon_laptops = BashOperator(
        task_id="scrape_amazon_laptops",
        bash_command=f"{SKIP_IF_NO_SCRAPE}cd {ROOT} && python scripts/run_amazon_ingestion.py{LAPTOPS}",
        skip_on_exit_code=SKIP,
        trigger_rule="all_done",              # after the phone scrape, whatever its result: never two at once
        retry_delay=timedelta(minutes=30),
        execution_timeout=timedelta(minutes=45),
    )
    wait_noon_laptops = PythonSensor(
        task_id="wait_noon_laptops",
        python_callable=noon_bronze_ready,
        op_kwargs={"date": "{{ params.date }}", "scrape": "{{ params.scrape }}", "category": "laptops"},
        mode="reschedule",
        poke_interval=5 * 60,
        timeout=9 * 60 * 60,                   # the Windows task scrapes laptops after the phones
        retries=3,
        retry_delay=timedelta(minutes=2),
    )
    laptops_bronze_to_silver = BashOperator(
        task_id="laptops_bronze_to_silver",
        bash_command=f"bash {ROOT}/scripts/run_spark_job.sh spark_jobs/bronze_to_silver.py{LAPTOPS}{DATE_ARG}",
        trigger_rule="all_done",              # one store (or the phones) failing must not block it
        execution_timeout=timedelta(minutes=30),
    )
    laptops_silver_to_gold = BashOperator(
        task_id="laptops_silver_to_gold",
        bash_command=f"bash {ROOT}/scripts/run_spark_job.sh spark_jobs/silver_to_gold.py{LAPTOPS}{DATE_ARG}",
        execution_timeout=timedelta(minutes=30),
    )
    laptops_ok = BashOperator(
        task_id="laptops_ok",
        bash_command="echo 'laptops: both stores scraped and gold_laptops is up to date'",
        retries=0,
    )
    scrape_amazon >> scrape_amazon_laptops
    # check_api: the phones' Spark jobs are done, so the two never write to the Iceberg catalog at once
    [scrape_amazon_laptops, wait_noon_laptops, check_api] >> laptops_bronze_to_silver >> laptops_silver_to_gold
    [scrape_amazon_laptops, wait_noon_laptops, laptops_silver_to_gold] >> laptops_ok

    # ---------------------------------------------------------------- live website (11 Dec 2026)
    publish_supabase = BashOperator(
        task_id="publish_supabase",
        # trailing space: a command ending in ".sh" would be read by Airflow as a template file name
        bash_command=f"bash {ROOT}/scripts/publish_supabase.sh ",
        trigger_rule="all_done",              # publish whatever Gold has, even if one branch failed today
        skip_on_exit_code=SKIP,               # SUPABASE_DB_URL not set yet: skipped, not failed
        retries=2,
        retry_delay=timedelta(minutes=10),    # Supabase or the network may be briefly down
        execution_timeout=timedelta(minutes=15),
    )
    [check_api, laptops_silver_to_gold] >> publish_supabase
