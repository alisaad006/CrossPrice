"""API tests with a fake Gold (no Trino needed). Real-data check: debug/run_api_check or docs/api_contract.md."""
import re

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from api.config import Settings  # noqa: E402
from api.db import _plain, cached  # noqa: E402
from api.main import create_app  # noqa: E402
from api.repository import GoldRepository  # noqa: E402

P15 = "0ae588064346c810"
P17 = "1b2c3d4e5f607182"
LATEST = [
    dict(product_key=P15, brand="Apple", model="iPhone 15", storage="128GB", storage_gb=128, condition="New",
         platform_key="amazon", platform_name="Amazon.eg", dt="2026-11-19", price=45000.0,
         url="https://www.amazon.eg/dp/B0X", image_url="https://img/a.jpg", color="Black", listings=2,
         stock_status="in_stock"),
    dict(product_key=P15, brand="Apple", model="iPhone 15", storage="128GB", storage_gb=128, condition="New",
         platform_key="noon", platform_name="Noon", dt="2026-11-19", price=44500.0,
         url="https://www.noon.com/x", image_url=None, color=None, listings=1, stock_status="out_of_stock"),
    dict(product_key=P17, brand="Apple", model="iPhone 17", storage="256GB", storage_gb=256, condition="Refurbished",
         platform_key="noon", platform_name="Noon", dt="2026-11-19", price=50000.0,
         url="https://www.noon.com/y", image_url=None, color="Blue", listings=1),
]
MATCHED = [
    dict(product_key=P15, brand="Apple", model="iPhone 15", storage="128GB", storage_gb=128, condition="New",
         listings=3, platforms=["amazon", "noon"], colors=["Black"], on_both_stores=True,
         first_seen="2026-11-17", last_seen="2026-11-19"),
    dict(product_key=P17, brand="Apple", model="iPhone 17", storage="256GB", storage_gb=256,
         condition="Refurbished", listings=1, platforms=["noon"], colors=["Blue"], on_both_stores=False,
         first_seen="2026-11-19", last_seen="2026-11-19"),
]
COMPARISON = [
    dict(product_key=P15, brand="Apple", model="iPhone 15", storage="128GB", storage_gb=128, condition="New",
         dt="2026-11-19", amazon_price=45000.0, noon_price=44500.0, cheapest_platform="noon", saving=500.0,
         saving_pct=1.1),
]
HISTORY = [
    dict(product_key=P15, platform_key="amazon", dt="2026-11-17", price=46000.0),
    dict(product_key=P15, platform_key="noon", dt="2026-11-17", price=45500.0),
    dict(product_key=P15, platform_key="amazon", dt="2026-11-18", price=45500.0),
    dict(product_key=P15, platform_key="amazon", dt="2026-11-19", price=45000.0),
    dict(product_key=P15, platform_key="noon", dt="2026-11-19", price=44500.0),
]


INSIGHT_ROWS = {
    "v_market_daily": [dict(dt="2026-11-19", amazon_products=1, noon_products=1, amazon_listings=1, noon_listings=1,
                            compared=1, amazon_cheaper=0, noon_cheaper=1, same_price=0, avg_saving=500.0,
                            avg_saving_pct=1.1)],
    "v_price_moves": [dict(product_key=P15, model="iPhone 15", storage_gb=128, condition="New",
                           platform_key="noon", price_now=44500.0, price_before=45500.0, change=-1000.0,
                           change_pct=-2.2)],
    "v_generation_index": [], "v_storage_ladder": [], "v_condition_gap": [], "v_price_bands": [],
    "v_color_premium": [], "v_competition": [], "v_stock": [],
    "v_brand_summary": [dict(brand="Samsung", phones=40, amazon_phones=30, noon_phones=25, amazon_listings=60,
                             noon_listings=50, min_price=4999.0, avg_price=21000.0, median_price=15000.0,
                             max_price=95000.0, on_both=12, amazon_cheaper=5, noon_cheaper=7, avg_gap=900.0)],
    "v_pipeline_daily": [dict(dt="2026-11-19", platform_key="noon", rows=10, products=5, loaded_at="x")],
    "v_quality_daily": None,          # not built yet
    "v_runs": [],
}


class FakeGold:
    """Answers the repository's SQL from the lists above; records every call."""

    def __init__(self, fail=False):
        self.calls, self.fail = [], fail

    def __call__(self, sql, params=()):
        self.calls.append((sql, params))
        if self.fail:
            raise ConnectionError("trino down")
        if "GROUP BY platform_key, platform_name" in sql:
            return [dict(platform_key="amazon", platform_name="Amazon.eg", offers=1, dt="2026-11-19")]
        for table, rows in INSIGHT_ROWS.items():
            if f"FROM {table} " in sql:
                if rows is None:
                    raise RuntimeError(f"Table 'iceberg.gold.{table}' does not exist")
                return [dict(r) for r in rows]
        if "max(dt) AS dt FROM v_latest_prices" in sql:
            return [{"dt": max(r["dt"] for r in LATEST)}]
        if "FROM v_latest_prices" in sql:
            rows = LATEST if "WHERE" not in sql else [r for r in LATEST if r["product_key"] == params[0]]
            return sorted(rows, key=lambda r: r["price"]) if "ORDER BY price" in sql else rows
        if "FROM v_matched_products" in sql:
            if "product_key = ?" in sql:
                return [r for r in MATCHED if r["product_key"] == params[0]]
            if "on_both_stores = ?" in sql:
                return [r for r in MATCHED if r["on_both_stores"] == params[0]]
            return MATCHED
        if "FROM v_price_comparison" in sql:
            limit = int(re.search(r"LIMIT (\d+)", sql).group(1))
            return COMPARISON[:limit]
        if "FROM v_price_history" in sql:
            key, offset = params
            latest = max(r["dt"] for r in HISTORY)
            from datetime import date, timedelta
            start = (date.fromisoformat(latest) + timedelta(days=offset)).isoformat()
            return [r for r in HISTORY if r["product_key"] == key and r["dt"] > start]
        raise AssertionError(f"unexpected SQL: {sql}")


@pytest.fixture
def fake():
    return FakeGold()


@pytest.fixture
def client(fake):
    return TestClient(create_app(GoldRepository(fake), Settings()))


def test_health_ok(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "latest_date": "2026-11-19"}


def test_health_down():
    c = TestClient(create_app(GoldRepository(FakeGold(fail=True)), Settings()))
    r = c.get("/api/health")
    assert r.status_code == 503 and r.json() == {"status": "down"}


def test_offers_shape_matches_frontend_adapter(client):
    r = client.get("/api/offers")
    assert r.status_code == 200
    offers = r.json()
    assert len(offers) == 3
    first = offers[0]
    # fields frontend/src/lib/adapter.ts reads
    for f in ("source", "source_product_id", "title", "brand", "model", "storage", "color", "condition",
              "price", "currency", "stock_status", "url", "image_url", "dt", "product_key"):
        assert f in first
    assert first["source"] in ("amazon", "noon")
    assert first["condition"] == "new"            # lower-case for the frontend
    assert first["title"] == "Apple iPhone 15 128GB"
    assert {o["source"] for o in offers if o["product_key"] == P15} == {"amazon", "noon"}


def test_products_and_filter(client):
    assert len(client.get("/api/products").json()) == 2
    both = client.get("/api/products", params={"on_both_stores": "true"}).json()
    assert [p["product_key"] for p in both] == [P15]
    assert both[0]["platforms"] == ["amazon", "noon"] and both[0]["condition"] == "new"


def test_product_detail_has_offers_cheapest_first(client):
    r = client.get(f"/api/products/{P15}")
    assert r.status_code == 200
    body = r.json()
    assert body["model"] == "iPhone 15" and body["on_both_stores"] is True
    assert [o["source"] for o in body["offers"]] == ["noon", "amazon"]


def test_product_not_found(client):
    r = client.get("/api/products/ffffffffffffffff")
    assert r.status_code == 404


@pytest.mark.parametrize("bad", ["abc", "0AE588064346C810", "0ae588064346c810x", "'; DROP TABLE x;--"])
def test_bad_product_key_rejected_before_sql(client, fake, bad):
    r = client.get(f"/api/products/{bad}/history")
    assert r.status_code in (404, 422)
    assert not any("v_price_history" in sql for sql, _ in fake.calls)


def test_history_pivots_stores_per_day(client):
    r = client.get(f"/api/products/{P15}/history", params={"days": 30})
    assert r.status_code == 200
    assert r.json() == [
        {"date": "2026-11-17", "amazon": 46000.0, "noon": 45500.0},
        {"date": "2026-11-18", "amazon": 45500.0, "noon": None},
        {"date": "2026-11-19", "amazon": 45000.0, "noon": 44500.0},
    ]


def test_history_days_window_and_params(client, fake):
    r = client.get(f"/api/products/{P15}/history", params={"days": 1})
    assert [p["date"] for p in r.json()] == ["2026-11-19"]
    sql, params = fake.calls[-1]
    assert params == (P15, -1) and "?" in sql        # values bound, not pasted into SQL


@pytest.mark.parametrize("days", [0, 366, -5])
def test_history_days_bounds(client, days):
    assert client.get(f"/api/products/{P15}/history", params={"days": days}).status_code == 422


def test_comparison(client):
    r = client.get("/api/comparison", params={"limit": 10})
    assert r.status_code == 200
    row = r.json()[0]
    assert row["cheapest_platform"] == "noon" and row["saving"] == 500.0 and row["saving_pct"] == 1.1
    assert client.get("/api/comparison", params={"limit": 0}).status_code == 422


def test_trino_down_gives_503_not_500():
    c = TestClient(create_app(GoldRepository(FakeGold(fail=True)), Settings()))
    for path in ("/api/offers", "/api/products", f"/api/products/{P15}", "/api/comparison"):
        r = c.get(path)
        assert r.status_code == 503, path
        assert "trino" not in r.text.lower()      # no internals leaked


def test_cors_allows_frontend_origin(client):
    r = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r.headers.get("access-control-allow-origin") == "http://localhost:5173"
    r = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in r.headers


def test_cache_reuses_answer():
    calls = []

    def q(sql, params=()):
        calls.append(sql)
        return [{"n": len(calls)}]
    c = cached(q, seconds=60)
    assert c("SELECT 1", ()) == c("SELECT 1", ()) == [{"n": 1}]
    c("SELECT 2", ())
    assert len(calls) == 2


def test_plain_converts_trino_types():
    from datetime import date
    from decimal import Decimal
    assert _plain(Decimal("45000.50")) == 45000.5
    assert _plain(date(2026, 11, 19)) == "2026-11-19"
    assert _plain(["a", Decimal("1")]) == ["a", 1.0]


def test_openapi_lists_all_endpoints(client):
    paths = set(client.get("/api/openapi.json").json()["paths"])
    assert paths == {"/api/health", "/api/offers", "/api/products", "/api/products/{product_key}",
                     "/api/products/{product_key}/history", "/api/comparison", "/api/ask",
                     "/api/insights", "/api/insights/pipeline"}


def test_insights_has_every_section(client):
    body = client.get("/api/insights").json()
    assert body["missing"] == []
    assert body["market_daily"][0]["noon_cheaper"] == 1
    assert body["price_moves"][0]["condition"] == "new"          # lower-cased like the other endpoints
    assert body["stores"][0]["platform_key"] == "amazon"
    assert {"generation_index", "storage_ladder", "condition_gap", "price_bands", "color_premium",
            "competition", "stock", "brand_summary"} <= set(body)
    assert body["brand_summary"][0]["brand"] == "Samsung"


def test_pipeline_reports_a_missing_table_instead_of_failing(client):
    body = client.get("/api/insights/pipeline").json()
    assert body["quality_daily"] is None and body["missing"] == ["quality_daily"]
    assert body["pipeline_daily"][0]["rows"] == 10


def test_insights_503_when_trino_down():
    c = TestClient(create_app(GoldRepository(FakeGold(fail=True)), Settings()))
    assert c.get("/api/insights").status_code == 503


def test_test_days_are_hidden_but_kept():
    from api.repository import since
    rows = [{"dt": "2026-10-24", "avg_saving": 61745}, {"dt": "2026-11-17", "avg_saving": 4033}, {"brand": "Apple"},
            {"run_at": "2026-11-16T07:40:00"}, {"run_at": "2026-11-25T07:40:00"}]
    assert since(rows, "2026-11-17") == [rows[1], rows[2], rows[4]]
    assert since(rows, "") == rows and since(None, "2026-11-17") is None


def test_insights_and_history_start_at_data_from():
    from datetime import date
    def q(sql, params):
        if "v_market_daily" in sql:
            return [{"dt": date(2026, 10, 24), "avg_saving": 61745.0}, {"dt": date(2026, 11, 25), "avg_saving": 4143.0}]
        if "v_price_history" in sql:
            return [{"platform_key": "noon", "dt": "2026-11-16", "price": 1.0}, {"platform_key": "noon", "dt": "2026-11-18", "price": 2.0}]
        return []
    repo = GoldRepository(q, "2026-11-17")
    assert [r["avg_saving"] for r in repo.insights()["market_daily"]] == [4143.0]
    assert [p["date"] for p in repo.history("k", 90)] == ["2026-11-18"]
    assert len(GoldRepository(q).insights()["market_daily"]) == 2


def test_offers_carry_the_real_stock_status(client):
    """Test3 #1: the API used to send in_stock for every offer."""
    stock = {(o["product_key"], o["source"]): o["stock_status"] for o in client.get("/api/offers").json()}
    assert stock[(P15, "amazon")] == "in_stock"
    assert stock[(P15, "noon")] == "out_of_stock"
    assert stock[(P17, "noon")] == "unknown"          # Gold had no stock status for it: never claimed in stock


def test_offers_work_on_gold_without_stock_status_column():
    """Gold built before the column existed: offers still load, all shown as unknown."""
    calls = []

    def old_gold(sql, params=()):
        calls.append(sql)
        if "stock_status" in sql:
            raise RuntimeError("Column 'stock_status' cannot be resolved")
        return [{k: v for k, v in r.items() if k != "stock_status"} for r in LATEST]

    offers = GoldRepository(old_gold).offers()
    assert len(offers) == 3 and {o["stock_status"] for o in offers} == {"unknown"}
    assert len(calls) == 2


# ------------------------------------------------------------------ laptops (?category=laptops, Gold namespace gold_laptops)
def _two_categories():
    phones, laptops = FakeGold(), FakeGold()
    return phones, laptops, TestClient(create_app(GoldRepository(phones), Settings(), laptops=GoldRepository(laptops)))


def test_category_laptops_reads_the_laptops_namespace():
    phones, laptops, c = _two_categories()
    assert c.get("/api/offers?category=laptops").status_code == 200
    assert laptops.calls and not phones.calls
    assert c.get("/api/products/aaaaaaaaaaaaaaaa/history?category=laptops").status_code == 200
    assert c.get("/api/insights?category=laptops").status_code == 200
    assert not phones.calls


def test_no_category_means_phones():
    phones, laptops, c = _two_categories()
    assert c.get("/api/offers").status_code == 200
    assert c.get("/api/offers?category=mobiles").status_code == 200
    assert phones.calls and not laptops.calls


def test_unknown_category_is_rejected():
    _, _, c = _two_categories()
    assert c.get("/api/offers?category=tablets").status_code == 422


def test_settings_laptops_schema_default():
    assert Settings().laptops_schema == "gold_laptops"
