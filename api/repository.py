"""Reads the Gold serving and insight tables (v_*). SQL lives here and nowhere else.

Columns: docs/data_contract.md section 2. Responses: docs/api_contract.md.
"""
from api.db import Query

PRODUCT_COLS = "product_key, brand, model, storage, storage_gb, condition"


def _condition(value):
    return value.lower() if isinstance(value, str) else value


def to_offer(row: dict) -> dict:
    """One store's cheapest offer for one product, in the field names the frontend adapter reads."""
    return {
        "product_key": row["product_key"],
        "source": row["platform_key"],
        "store_name": row["platform_name"],
        "source_product_id": row["product_key"],
        "title": " ".join(str(v) for v in (row["brand"], row["model"], row["storage"]) if v),
        "brand": row["brand"],
        "model": row["model"],
        "storage": row["storage"],
        "storage_gb": row["storage_gb"],
        "color": row["color"],
        "condition": _condition(row["condition"]),
        "price": row["price"],
        "currency": "EGP",
        "stock_status": row.get("stock_status") or "unknown",   # unknown: the store card did not say
        "listings": row["listings"],
        "url": row["url"],
        "image_url": row["image_url"],
        "dt": row["dt"],
    }


def to_product(row: dict) -> dict:
    out = {k: row[k] for k in ("product_key", "brand", "model", "storage", "storage_gb")}
    out["condition"] = _condition(row["condition"])
    for k in ("listings", "platforms", "colors", "on_both_stores", "first_seen", "last_seen"):
        if k in row:
            out[k] = row[k]
    return out


def to_comparison(row: dict) -> dict:
    out = to_product(row)
    out.update({k: row[k] for k in ("dt", "amazon_price", "noon_price", "cheapest_platform", "saving", "saving_pct")})
    return out


# ------------------------------------------------------------------ insights (spark_jobs/gold_insights.py)
INSIGHT_QUERIES = {
    "stores": "SELECT platform_key, platform_name, count(*) AS offers, max(dt) AS dt "
              "FROM v_latest_prices GROUP BY platform_key, platform_name ORDER BY platform_key",
    "market_daily": "SELECT * FROM v_market_daily ORDER BY dt",
    "price_moves": "SELECT * FROM v_price_moves ORDER BY model, storage_gb, condition, platform_key",
    "generation_index": "SELECT * FROM v_generation_index ORDER BY dt, brand, generation, condition",
    "storage_ladder": "SELECT * FROM v_storage_ladder ORDER BY model, condition, storage_gb",
    "condition_gap": "SELECT * FROM v_condition_gap ORDER BY model, storage_gb",
    "price_bands": "SELECT * FROM v_price_bands ORDER BY band_order, platform_key",
    "color_premium": "SELECT * FROM v_color_premium ORDER BY model, storage_gb, condition, price",
    "competition": "SELECT * FROM v_competition ORDER BY listings DESC, model",
    "stock": "SELECT * FROM v_stock ORDER BY platform_key, stock_status",
    "brand_summary": "SELECT * FROM v_brand_summary ORDER BY phones DESC, brand",
}
PIPELINE_QUERIES = {
    "pipeline_daily": "SELECT dt, platform_key, rows, products, loaded_at FROM v_pipeline_daily ORDER BY dt, platform_key",
    "quality_daily": "SELECT * FROM v_quality_daily ORDER BY dt, platform_key, reason",
    "runs": "SELECT * FROM v_runs ORDER BY run_at DESC",
}


def _lower_condition(rows: list[dict]) -> list[dict]:
    for r in rows:
        if "condition" in r:
            r["condition"] = _condition(r["condition"])
    return rows


def _day(row: dict) -> str:
    v = row.get("dt", row.get("run_at"))
    return str(v)[:10] if v is not None else ""


def since(rows: list[dict] | None, first_day: str | None) -> list[dict] | None:
    """Drop rows dated before `first_day` (the test days); rows without a date are kept."""
    if not first_day or rows is None:
        return rows
    return [r for r in rows if not _day(r) or _day(r) >= first_day]


def _sections(query, queries: dict, first_day: str | None = None) -> dict:
    """Run every query; a section whose table is missing comes back as null (listed in `missing`).
    If all of them fail the data source is down, so the error is raised."""
    out, missing, last_error = {}, [], None
    for name, sql in queries.items():
        try:
            out[name] = since(_lower_condition([dict(r) for r in query(sql, ())]), first_day)
        except Exception as exc:  # table not built yet (Gold not re-run) or Trino down
            out[name], last_error = None, exc
            missing.append(name)
    if len(missing) == len(queries):
        raise last_error
    out["missing"] = missing
    return out


class GoldRepository:
    def __init__(self, query: Query, data_from: str | None = None):
        self._q = query
        self._from = data_from or None

    def latest_date(self) -> str | None:
        rows = self._q("SELECT max(dt) AS dt FROM v_latest_prices", ())
        return rows[0]["dt"] if rows else None

    def offers(self) -> list[dict]:
        rows = self._offer_rows("ORDER BY model, storage_gb, condition, platform_key", ())
        return [to_offer(r) for r in rows]

    def _offer_rows(self, tail: str, params: tuple) -> list[dict]:
        """Rows of v_latest_prices. Gold built before v3.11.0 has no stock_status column yet:
        then the offers are read without it and shown as unknown (never as in stock)."""
        cols = f"{PRODUCT_COLS}, platform_key, platform_name, dt, price, url, image_url, color, listings"
        try:
            return self._q(f"SELECT {cols}, stock_status FROM v_latest_prices {tail}", params)
        except Exception as exc:
            if "stock_status" not in str(exc):
                raise
            return self._q(f"SELECT {cols} FROM v_latest_prices {tail}", params)

    def products(self, on_both_stores: bool | None = None) -> list[dict]:
        sql = (f"SELECT {PRODUCT_COLS}, listings, platforms, colors, on_both_stores, first_seen, last_seen "
               "FROM v_matched_products")
        params: tuple = ()
        if on_both_stores is not None:
            sql += " WHERE on_both_stores = ?"
            params = (on_both_stores,)
        sql += " ORDER BY model, storage_gb, condition"
        return [to_product(r) for r in self._q(sql, params)]

    def product(self, product_key: str) -> dict | None:
        rows = self._q(
            f"SELECT {PRODUCT_COLS}, listings, platforms, colors, on_both_stores, first_seen, last_seen "
            "FROM v_matched_products WHERE product_key = ?", (product_key,))
        if not rows:
            return None
        product = to_product(rows[0])
        offers = self._offer_rows("WHERE product_key = ? ORDER BY price", (product_key,))
        product["offers"] = [to_offer(r) for r in offers]
        return product

    def comparison(self, limit: int) -> list[dict]:
        rows = self._q(
            f"SELECT {PRODUCT_COLS}, dt, amazon_price, noon_price, cheapest_platform, saving, saving_pct "
            f"FROM v_price_comparison ORDER BY saving DESC, model LIMIT {int(limit)}", ())
        return [to_comparison(r) for r in rows]

    def history(self, product_key: str, days: int) -> list[dict]:
        """[{date, amazon, noon}] for the last `days` days that Gold has (ending on Gold's latest day)."""
        rows = self._q(
            "SELECT platform_key, dt, price FROM v_price_history "
            "WHERE product_key = ? AND dt > date_add('day', ?, (SELECT max(dt) FROM v_price_history)) "
            "ORDER BY dt", (product_key, -int(days)))
        by_day: dict[str, dict] = {}
        for r in since([dict(r) for r in rows], self._from):
            point = by_day.setdefault(r["dt"], {"date": r["dt"], "amazon": None, "noon": None})
            if r["platform_key"] in ("amazon", "noon"):
                point[r["platform_key"]] = r["price"]
        return list(by_day.values())

    def insights(self) -> dict:
        """Everything the Insights page draws, in one response."""
        return _sections(self._q, INSIGHT_QUERIES, self._from)

    def pipeline(self) -> dict:
        """Data-monitor section: rows per day per store, quarantine reasons, recent Silver runs."""
        return _sections(self._q, PIPELINE_QUERIES, self._from)
