"""The live website's data path (11 Dec 2026): the API's Trino SQL also runs on Postgres (Supabase), and
scripts/publish_supabase.py copies every table the API reads. A real Postgres test runs when PG_TEST_URL is set."""
import importlib.util
import os
import re
from pathlib import Path

import pytest

from api.config import Settings
from api.db import make_query, to_postgres
from api.repository import INSIGHT_QUERIES, PIPELINE_QUERIES

ROOT = Path(__file__).resolve().parent.parent


def _publish():
    spec = importlib.util.spec_from_file_location("publish_supabase", ROOT / "scripts" / "publish_supabase.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_placeholders_and_date_add_become_postgres():
    sql = ("SELECT platform_key, dt, price FROM v_price_history WHERE product_key = ? "
           "AND dt > date_add('day', ?, (SELECT max(dt) FROM v_price_history)) ORDER BY dt")
    out = to_postgres(sql)
    assert "?" not in out and out.count("%s") == 2
    assert "((SELECT max(dt) FROM v_price_history) + (%s) * interval '1 day')" in out
    assert "date_add" not in out


def test_fixed_day_count_and_percent_signs():
    out = to_postgres("SELECT 1 FROM t WHERE dt > date_add('day', -30, (SELECT max(dt) FROM v_price_history)) AND a LIKE '5%'")
    assert "(-30) * interval '1 day'" in out and "'5%%'" in out


def test_every_repository_query_needs_no_other_trino_function():
    for sql in (*INSIGHT_QUERIES.values(), *PIPELINE_QUERIES.values()):
        assert not re.search(r"\b(date_add|date_diff|approx_|element_at|cardinality)\b", sql, re.I), sql


def test_backend_is_chosen_by_settings(monkeypatch):
    monkeypatch.setenv("DATA_BACKEND", "postgres")
    q = make_query(Settings())
    monkeypatch.setenv("DATABASE_URL", "")
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        q("SELECT 1", ())
    monkeypatch.setenv("DATA_BACKEND", "mysql")
    with pytest.raises(ValueError):
        make_query(Settings())


def test_publish_copies_every_table_the_api_reads():
    tables = set(_publish().tables())
    named = {m for sql in (*INSIGHT_QUERIES.values(), *PIPELINE_QUERIES.values()) for m in re.findall(r"FROM\s+(v_\w+)", sql)}
    assert {"v_latest_prices", "v_matched_products", "v_price_comparison", "v_price_history"} <= tables
    assert named <= tables


@pytest.mark.parametrize("trino,pg", [
    ("varchar", "text"), ("varchar(20)", "text"), ("decimal(12, 2)", "numeric(12,2)"), ("bigint", "bigint"),
    ("double", "double precision"), ("date", "date"), ("boolean", "boolean"), ("array(varchar)", "text[]"),
    ("timestamp(6)", "timestamp"), ("timestamp(6) with time zone", "timestamptz"), ("map(varchar, bigint)", "jsonb")])
def test_trino_types_map_to_postgres(trino, pg):
    assert _publish().pg_type(trino) == pg


def test_publish_without_a_url_is_a_skip(monkeypatch):
    monkeypatch.delenv("SUPABASE_DB_URL", raising=False)
    assert _publish().main() == 99


@pytest.mark.skipif(not os.getenv("PG_TEST_URL"), reason="set PG_TEST_URL to a throwaway Postgres to run")
def test_round_trip_on_a_real_postgres(monkeypatch):
    """publish -> API with DATA_BACKEND=postgres -> the same answers as the repository gives on Trino."""
    import datetime as dt
    from decimal import Decimal
    from fastapi.testclient import TestClient
    from api.main import create_app

    pub = _publish()
    day = dt.date(2026, 12, 7)
    text, num = "text", "numeric(12,2)"
    gold = {
        "v_latest_prices": ([(c, t) for c, t in [("product_key", text), ("brand", text), ("model", text), ("storage", text),
                             ("storage_gb", "integer"), ("condition", text), ("platform_key", text), ("platform_name", text),
                             ("dt", "date"), ("price", num), ("url", text), ("image_url", text), ("color", text),
                             ("listings", "bigint"), ("stock_status", text)]],
                            [("2204e5dccee33771", "Apple", "iPhone 17", "256GB", 256, "NEW", p, n, day, Decimal(v), "u", None, "Sage", 1, "in_stock")
                             for p, n, v in (("amazon", "Amazon.eg", "73625.28"), ("noon", "Noon", "71999.00"))]),
        "v_price_history": ([("product_key", text), ("platform_key", text), ("dt", "date"), ("price", num)],
                            [("2204e5dccee33771", "noon", day - dt.timedelta(days=d), Decimal("71999")) for d in range(40)]),
    }
    pub.write(os.environ["PG_TEST_URL"], {"gold": gold}, None)
    monkeypatch.setenv("DATA_BACKEND", "postgres")
    monkeypatch.setenv("DATABASE_URL", os.environ["PG_TEST_URL"])
    monkeypatch.setenv("DATA_FROM", "")
    c = TestClient(create_app())
    assert c.get("/api/health").json() == {"status": "ok", "latest_date": "2026-12-07"}
    offers = c.get("/api/offers").json()
    assert [(o["source"], o["price"], o["condition"]) for o in offers] == [("amazon", 73625.28, "new"), ("noon", 71999.0, "new")]
    assert len(c.get("/api/products/2204e5dccee33771/history?days=30").json()) == 30
