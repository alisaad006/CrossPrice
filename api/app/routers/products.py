from fastapi import APIRouter, Query

from api.app.db import query

router = APIRouter()


def where_clause(clauses):
    return f"WHERE {' AND '.join(clauses)}" if clauses else ""


@router.get("/products")
def list_products(
    q: str | None = None,
    source: str | None = None,
    include_inactive: bool = False,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    clauses, params = [], []
    if q:
        clauses.append("lower(title) LIKE ?")
        params.append(f"%{q.lower()}%")
    if source:
        clauses.append("source = ?")
        params.append(source)
    if not include_inactive:
        # products_current keeps delisted items with is_active = false; the
        # default view should only contain products seen in the latest run.
        clauses.append("is_active = true")

    return query(
        f"SELECT * FROM gold.products_current {where_clause(clauses)} "
        f"ORDER BY item_id OFFSET {offset} LIMIT {limit}",
        params,
    )


@router.get("/products/{item_id}/history")
def history(item_id: str, source: str | None = None):
    clauses, params = ["item_id = ?"], [item_id]
    if source:
        clauses.append("source = ?")
        params.append(source)

    return query(
        "SELECT source, scraped_at, price, availability "
        "FROM silver.observations "
        f"{where_clause(clauses)} ORDER BY scraped_at",
        params,
    )


@router.get("/changes")
def changes(
    source: str | None = None,
    item_id: str | None = None,
    limit: int = Query(50, ge=1, le=200),
):
    clauses, params = [], []
    if source:
        clauses.append("source = ?")
        params.append(source)
    if item_id:
        clauses.append("item_id = ?")
        params.append(item_id)

    return query(
        f"SELECT * FROM gold.price_changes {where_clause(clauses)} "
        f"ORDER BY scraped_at DESC LIMIT {limit}",
        params,
    )
