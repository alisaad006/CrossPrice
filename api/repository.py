"""Reads the four Gold serving tables (v_*). SQL lives here and nowhere else.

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
        "stock_status": "in_stock",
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


class GoldRepository:
    def __init__(self, query: Query):
        self._q = query

    def latest_date(self) -> str | None:
        rows = self._q("SELECT max(dt) AS dt FROM v_latest_prices", ())
        return rows[0]["dt"] if rows else None

    def offers(self) -> list[dict]:
        rows = self._q(
            f"SELECT {PRODUCT_COLS}, platform_key, platform_name, dt, price, url, image_url, color, listings "
            "FROM v_latest_prices ORDER BY model, storage_gb, condition, platform_key", ())
        return [to_offer(r) for r in rows]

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
        offers = self._q(
            f"SELECT {PRODUCT_COLS}, platform_key, platform_name, dt, price, url, image_url, color, listings "
            "FROM v_latest_prices WHERE product_key = ? ORDER BY price", (product_key,))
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
        for r in rows:
            point = by_day.setdefault(r["dt"], {"date": r["dt"], "amazon": None, "noon": None})
            if r["platform_key"] in ("amazon", "noon"):
                point[r["platform_key"]] = r["price"]
        return list(by_day.values())
