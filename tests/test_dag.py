"""The Airflow DAG loads and has the right shape. Needs apache-airflow (skipped otherwise)."""
from pathlib import Path

import pytest

pytest.importorskip("airflow")
import importlib.util  # noqa: E402

DAGS = Path(__file__).resolve().parent.parent / "dags"


@pytest.fixture(scope="module")
def dag():
    spec = importlib.util.spec_from_file_location("crossprice_dag", DAGS / "mobile_pipeline_dag.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)          # an import error fails every test here
    assert module.dag.dag_id == "crossprice_daily"
    return module.dag


def test_tasks_and_order(dag):
    assert set(dag.task_ids) == {"scrape_amazon", "wait_noon_bronze", "bronze_to_silver", "silver_to_gold",
                                 "check_api", "all_stores_ok", "scrape_amazon_laptops", "wait_noon_laptops",
                                 "laptops_bronze_to_silver", "laptops_silver_to_gold", "laptops_ok", "publish_supabase"}
    assert dag.get_task("bronze_to_silver").upstream_task_ids == {"scrape_amazon", "wait_noon_bronze"}
    assert dag.get_task("silver_to_gold").upstream_task_ids == {"bronze_to_silver"}
    assert dag.get_task("check_api").upstream_task_ids == {"silver_to_gold"}


def test_publish_to_supabase_after_both_gold_branches(dag):
    t = dag.get_task("publish_supabase")
    assert t.upstream_task_ids == {"check_api", "laptops_silver_to_gold"}
    assert t.trigger_rule == "all_done" and not t.bash_command.endswith(".sh")


def test_one_store_failing_does_not_block_the_other(dag):
    assert dag.get_task("bronze_to_silver").trigger_rule == "all_done"


def test_schedule_once_a_day_cairo_no_backfill(dag):
    assert dag.catchup is False and dag.max_active_runs == 1
    assert str(dag.timezone.name) == "Africa/Cairo"


def test_run_fails_when_a_store_is_missing(dag):
    t = dag.get_task("all_stores_ok")
    assert t.upstream_task_ids == {"scrape_amazon", "wait_noon_bronze", "check_api"}
    assert t.trigger_rule == "all_success"
    assert not t.downstream_task_ids                      # a leaf, so it decides the run state


def test_noon_sensor_waits_politely(dag):
    s = dag.get_task("wait_noon_bronze")
    assert s.mode == "reschedule" and s.poke_interval == 300 and s.timeout == 7200


def test_noon_sensor_logic(monkeypatch, dag):
    import sys
    import types
    ready = dag.get_task("wait_noon_bronze").python_callable
    seen = {}

    class FakeClient:
        def __init__(self, objects):
            self.objects = objects

        def list_objects(self, bucket, prefix):
            seen["prefix"] = prefix
            return iter(self.objects)

    fake = types.ModuleType("ingestion.minio_client")
    fake.get_bucket_name = lambda: "lake"
    monkeypatch.setitem(sys.modules, "ingestion.minio_client", fake)

    fake.get_minio_client = lambda: FakeClient(["file.json"])
    assert ready(date="2026-11-19", scrape="True") is True
    assert seen["prefix"] == "bronze/noon/mobiles/dt=2026-11-19/"
    fake.get_minio_client = lambda: FakeClient([])
    assert ready(date="2026-11-19", scrape="True") is False
    assert ready(date="", scrape="False") is True       # scrape=false: nothing to wait for


def test_spark_steps_use_the_project_script(dag):
    for tid, job in (("bronze_to_silver", "bronze_to_silver.py"), ("silver_to_gold", "silver_to_gold.py")):
        cmd = dag.get_task(tid).bash_command
        assert "scripts/run_spark_job.sh" in cmd and job in cmd


def _render(dag, task_id, **params):
    from jinja2 import Environment
    task = dag.get_task(task_id)
    p = {"date": "", "scrape": True}
    p.update(params)
    return Environment().from_string(task.bash_command).render(params=p)


def test_date_param_is_passed_only_when_set(dag):
    assert "--date" not in _render(dag, "silver_to_gold")
    assert _render(dag, "silver_to_gold", date="2026-11-19").endswith("silver_to_gold.py --date 2026-11-19")


def test_scrape_false_skips_scrapers(dag):
    assert _render(dag, "scrape_amazon", scrape=False).startswith("echo 'scrape=false: skipped'; exit 99")
    assert "exit 99" not in _render(dag, "scrape_amazon")
    assert dag.get_task("scrape_amazon").skip_on_exit_code == [99]


def test_laptops_branch_runs_after_the_phones_and_never_blocks_them(dag):
    b2s = dag.get_task("laptops_bronze_to_silver")
    assert b2s.upstream_task_ids == {"scrape_amazon_laptops", "wait_noon_laptops", "check_api"}
    assert b2s.trigger_rule == "all_done"
    assert "--category laptops" in b2s.bash_command
    assert "--category laptops" in dag.get_task("laptops_silver_to_gold").bash_command
    assert dag.get_task("scrape_amazon_laptops").upstream_task_ids == {"scrape_amazon"}
    assert dag.get_task("scrape_amazon_laptops").trigger_rule == "all_done"
    # nothing of the phones waits for a laptop task
    phones = {"scrape_amazon", "wait_noon_bronze", "bronze_to_silver", "silver_to_gold", "check_api", "all_stores_ok"}
    for tid in phones:
        assert not (dag.get_task(tid).upstream_task_ids - phones)
    assert not dag.get_task("laptops_ok").downstream_task_ids


def test_amazon_phone_scrape_is_phones_only(dag):
    assert _render(dag, "scrape_amazon").endswith("run_amazon_ingestion.py --category mobiles")
    assert _render(dag, "scrape_amazon_laptops").endswith("run_amazon_ingestion.py --category laptops")


def test_noon_laptops_sensor(monkeypatch, dag):
    import sys
    import types
    seen = {}

    class FakeClient:
        def list_objects(self, bucket, prefix):
            seen["prefix"] = prefix
            return iter(["f.json"])

    fake = types.ModuleType("ingestion.minio_client")
    fake.get_bucket_name = lambda: "lake"
    fake.get_minio_client = lambda: FakeClient()
    monkeypatch.setitem(sys.modules, "ingestion.minio_client", fake)
    s = dag.get_task("wait_noon_laptops")
    assert s.python_callable(date="2026-12-02", scrape="True", category="laptops") is True
    assert seen["prefix"] == "bronze/noon/laptops/dt=2026-12-02/"
    assert s.op_kwargs["category"] == "laptops"
