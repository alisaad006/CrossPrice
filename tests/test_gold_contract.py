"""Gold contract tests that need no Spark: view files and docs/data_contract.md must agree.

    python -m pytest tests/test_gold_contract.py
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
VIEWS = {
    "v_latest_prices": ["product_key", "brand", "model", "storage", "storage_gb", "condition", "platform_key",
                        "platform_name", "dt", "price", "url", "image_url", "color", "listings", "stock_status"],
    "v_price_comparison": ["product_key", "brand", "model", "storage", "storage_gb", "condition", "dt",
                           "amazon_price", "noon_price", "cheapest_platform", "saving", "saving_pct"],
    "v_price_history": ["product_key", "platform_key", "dt", "date_key", "price"],
    "v_matched_products": ["product_key", "brand", "model", "storage", "storage_gb", "condition", "listings",
                           "platforms", "colors", "on_both_stores", "first_seen", "last_seen"],
}
TABLES = ["dim_platform", "dim_date", "fact_price", "dim_product", "dim_listing"]


def contract() -> str:
    return (ROOT / "docs" / "data_contract.md").read_text(encoding="utf-8")


def section(text: str, name: str) -> str:
    match = re.search(rf"^### {name}[^\n]*\n(.*?)(?=^#{{2,3}} |\Z)", text, re.S | re.M)
    assert match, f"{name} has no section in docs/data_contract.md"
    return match.group(1)


@pytest.mark.parametrize("view", VIEWS)
def test_view_file_creates_the_view_with_every_promised_column(view):
    sql = (ROOT / "warehouse" / "views" / f"{view}.sql").read_text(encoding="utf-8")
    assert f"CREATE OR REPLACE VIEW iceberg.gold.{view} AS" in sql
    for column in VIEWS[view]:
        assert re.search(rf"\b{column}\b", sql), f"{view}.sql does not select {column}"


@pytest.mark.parametrize("view", VIEWS)
def test_contract_lists_every_view_column(view):
    body = section(contract(), view)
    for column in VIEWS[view]:
        # whole word (or backticked), so `saving` does not pass because of `saving_pct`
        assert re.search(rf"`{re.escape(column)}`|\b{re.escape(column)}\b", body), \
            f"{column} missing from the {view} contract"
    assert "Example" in body


@pytest.mark.parametrize("table", TABLES)
def test_contract_documents_every_table(table):
    body = section(contract(), table)
    assert "Grain" in body and "Example" in body


def test_no_other_view_files():
    names = {p.stem for p in (ROOT / "warehouse" / "views").glob("*.sql")}
    assert names == set(VIEWS)