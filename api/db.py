"""Talks to the Gold tables. Everything else in the API only sees `query(sql, params) -> list[dict]`.

Two sources, the same SQL (api/repository.py):
  trino     the lakehouse on this PC (Docker): iceberg.gold / iceberg.gold_laptops
  postgres  the copy in Supabase that scripts/publish_supabase.py writes after every Gold run (the live site)
"""
import re
import time
from datetime import date, datetime
from decimal import Decimal
from typing import Callable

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
    import trino                                   # only the local API needs it (not the live one on Vercel)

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


# ------------------------------------------------------------------ Postgres (Supabase), 11 Dec 2026
_DATE_ADD = re.compile(r"date_add\('day',\s*(%s|-?\d+),\s*(\(SELECT max\(dt\) FROM \w+\))\)", re.I)
_SCHEMA = re.compile(r"^[a-z_][a-z0-9_]*$")


def to_postgres(sql: str) -> str:
    """The repository's Trino SQL in Postgres words: `?` placeholders become %s, and Trino's
    date_add('day', n, d) becomes d + n days. Everything else it uses is the same in both."""
    sql = sql.replace("%", "%%").replace("?", "%s")
    return _DATE_ADD.sub(r"(\2 + (\1) * interval '1 day')", sql)


def postgres_query(settings: Settings, schema: str | None = None) -> Query:
    """Reads the Supabase copy of a Gold namespace (a Postgres schema of the same name: gold, gold_laptops).
    One short connection per call: Vercel functions are stateless, Supabase's pooler keeps the real connections.
    Read-only transaction, so even a wrong query cannot change anything."""
    schema = schema or settings.trino_schema
    if not _SCHEMA.match(schema):
        raise ValueError(f"bad schema name: {schema!r}")

    def query(sql: str, params: tuple = ()) -> list[dict]:
        if not settings.database_url:
            raise RuntimeError("DATABASE_URL is not set")
        import psycopg                                 # only the live API (and the publish job) needs it
        from psycopg.rows import dict_row
        # prepare_threshold=None: the transaction pooler (port 6543) cannot keep prepared statements
        with psycopg.connect(settings.database_url, prepare_threshold=None, connect_timeout=10,
                             row_factory=dict_row) as conn:
            conn.read_only = True
            with conn.cursor() as cur:
                cur.execute(f"SET LOCAL search_path TO {schema}")       # same transaction, so the pooler keeps it
                cur.execute("SET LOCAL statement_timeout = '20s'")
                cur.execute(to_postgres(sql), tuple(params) if params else None)
                return [{c: _plain(v) for c, v in row.items()} for row in cur.fetchall()]
    return query


def make_query(settings: Settings, schema: str | None = None) -> Query:
    """The query function for settings.data_backend ("trino" on this PC, "postgres" on the live site)."""
    if settings.data_backend == "postgres":
        return postgres_query(settings, schema)
    if settings.data_backend != "trino":
        raise ValueError(f"DATA_BACKEND must be trino or postgres, not {settings.data_backend!r}")
    return trino_query(settings, schema)
