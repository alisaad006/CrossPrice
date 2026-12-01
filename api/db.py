"""Talks to Trino. Everything else in the API only sees `query(sql, params) -> list[dict]`."""
import time
from datetime import date, datetime
from decimal import Decimal
from typing import Callable

import trino

from api.config import Settings

Query = Callable[[str, tuple], list[dict]]


def _plain(value):
    """Trino returns Decimal / date; JSON wants float / ISO text."""
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    if isinstance(value, list):
        return [_plain(v) for v in value]
    return value


def trino_query(settings: Settings, schema: str | None = None) -> Query:
    """`schema`: the Gold namespace to read (default settings.trino_schema, the phones)."""
    def query(sql: str, params: tuple = ()) -> list[dict]:
        conn = trino.dbapi.connect(host=settings.trino_host, port=settings.trino_port, user=settings.trino_user,
                                   catalog=settings.trino_catalog, schema=schema or settings.trino_schema,
                                   http_scheme="http", request_timeout=30)
        try:
            cur = conn.cursor()
            cur.execute(sql, list(params) if params else None)
            rows = cur.fetchall()
            cols = [d[0] for d in cur.description]
            return [{c: _plain(v) for c, v in zip(cols, row)} for row in rows]
        finally:
            conn.close()
    return query


def cached(query: Query, seconds: int) -> Query:
    """Gold changes once a day, so the same answer can be reused for a short time."""
    store: dict[tuple, tuple[float, list[dict]]] = {}

    def wrapped(sql: str, params: tuple = ()) -> list[dict]:
        key = (sql, tuple(params))
        hit = store.get(key)
        now = time.monotonic()
        if hit and now - hit[0] < seconds:
            return hit[1]
        rows = query(sql, params)
        store[key] = (now, rows)
        return rows
    wrapped.clear = store.clear  # type: ignore[attr-defined]
    return wrapped
