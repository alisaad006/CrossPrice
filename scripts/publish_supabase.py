"""Copy the Gold serving tables from the lakehouse (Trino) to Supabase Postgres, for the live website.

Reverse ETL: the lakehouse on this PC stays the source of truth; Supabase only holds a read copy of the tables
the API reads (api/repository.py), in Postgres schemas with the same names (gold, gold_laptops).
The live API on Vercel (DATA_BACKEND=postgres) reads them with the same SQL as the local one.

Runs inside the crossprice-api container (it has the Trino and Postgres clients):
    docker cp scripts/publish_supabase.py crossprice-api:/tmp/publish_supabase.py
    docker exec -w /app -e PYTHONPATH=/app -e SUPABASE_DB_URL -e SUPABASE_READER_PASSWORD crossprice-api \
        python /tmp/publish_supabase.py
Airflow does this every day after Gold (task publish_supabase); scripts/publish_supabase.ps1 does it by hand.

Safe by design:
  - ONE transaction for everything: the site sees yesterday's tables until the new ones are complete, never half.
  - Nothing is published when the phones' v_latest_prices is empty (a broken Gold run must not empty the site).
  - Reads Trino only (SELECT / DESCRIBE); never writes to the lakehouse.
  - The live API logs in as crossprice_reader, which can only SELECT these schemas (if SUPABASE_READER_PASSWORD is set).
"""
import json
import os
import re
import sys
import time

from api.config import Settings
from api.repository import INSIGHT_QUERIES, PIPELINE_QUERIES

READER = "crossprice_reader"
CORE = ["v_latest_prices", "v_matched_products", "v_price_comparison", "v_price_history"]


def tables() -> list[str]:
    """Every table the API reads: the serving tables + the ones named in the insight queries (stays in sync)."""
    named = {m for sql in (*INSIGHT_QUERIES.values(), *PIPELINE_QUERIES.values())
             for m in re.findall(r"\bFROM\s+(v_\w+)", sql, re.I)}
    return CORE + sorted(named - set(CORE))


def pg_type(trino_type: str) -> str:
    t = trino_type.strip().lower()
    if t.startswith("array(") and t.endswith(")"):
        inner = pg_type(t[6:-1])
        return inner + "[]" if inner != "jsonb" else "jsonb"
    if t.startswith(("varchar", "char")):
        return "text"
    if t.startswith("decimal"):
        return "numeric" + t[len("decimal"):].replace(" ", "")
    if t.startswith("timestamp"):
        return "timestamptz" if "with time zone" in t else "timestamp"
    return {"integer": "integer", "bigint": "bigint", "smallint": "smallint", "tinyint": "smallint",
            "double": "double precision", "real": "real", "boolean": "boolean", "date": "date"}.get(t, "jsonb")


def read_namespace(settings: Settings, schema: str) -> dict:
    """{table: (columns [(name, pg_type)], rows [tuple])} for the tables that exist in this Gold namespace."""
    import trino
    out = {}
    conn = trino.dbapi.connect(host=settings.trino_host, port=settings.trino_port, user="crossprice-publish",
                               catalog=settings.trino_catalog, schema=schema, http_scheme="http", request_timeout=120)
    try:
        cur = conn.cursor()
        for table in tables():
            try:
                cur.execute(f"DESCRIBE {table}")
                cols = [(r[0], pg_type(r[1])) for r in cur.fetchall()]
                cur.execute(f"SELECT * FROM {table}")
                rows = cur.fetchall()
            except Exception as exc:                       # table not built in this namespace (yet)
                print(f"  {schema}.{table}: skipped ({str(exc).splitlines()[0][:90]})")
                continue
            out[table] = (cols, rows)
            print(f"  {schema}.{table}: {len(rows)} rows")
    finally:
        conn.close()
    return out


def write(pg_url: str, data: dict, reader_password: str | None) -> None:
    import psycopg
    from psycopg import sql
    with psycopg.connect(pg_url, prepare_threshold=None, connect_timeout=20) as conn:   # one transaction
        cur = conn.cursor()
        cur.execute("SET LOCAL statement_timeout = '5min'")
        if reader_password:
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (READER,))
            verb = "ALTER" if cur.fetchone() else "CREATE"
            cur.execute(sql.SQL(verb + " ROLE {} WITH LOGIN NOINHERIT PASSWORD {}").format(
                sql.Identifier(READER), sql.Literal(reader_password)))
            cur.execute(sql.SQL("ALTER ROLE {} SET statement_timeout = '20s'").format(sql.Identifier(READER)))
        for schema, tables_ in data.items():
            s = sql.Identifier(schema)
            cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(s))
            for table, (cols, rows) in tables_.items():
                t = sql.Identifier(schema, table)
                cur.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(t))
                cur.execute(sql.SQL("CREATE TABLE {} ({})").format(t, sql.SQL(", ").join(
                    sql.SQL("{} {}").format(sql.Identifier(c), sql.SQL(ty)) for c, ty in cols)))
                json_cols = {i for i, (_, ty) in enumerate(cols) if ty == "jsonb"}   # Trino maps / rows
                with cur.copy(sql.SQL("COPY {} ({}) FROM STDIN").format(
                        t, sql.SQL(", ").join(sql.Identifier(c) for c, _ in cols))) as cp:
                    for r in rows:
                        cp.write_row([json.dumps(v, default=str) if i in json_cols and v is not None else v
                                      for i, v in enumerate(r)])
            cur.execute(sql.SQL("CREATE TABLE IF NOT EXISTS {} (published_at timestamptz, tables int, rows int)")
                        .format(sql.Identifier(schema, "_published")))
            cur.execute(sql.SQL("INSERT INTO {} VALUES (now(), %s, %s)").format(sql.Identifier(schema, "_published")),
                        (len(tables_), sum(len(r) for _, r in tables_.values())))
            if reader_password:
                cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(s, sql.Identifier(READER)))
                cur.execute(sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(s, sql.Identifier(READER)))
        conn.commit()


def main() -> int:
    url = os.getenv("SUPABASE_DB_URL", "").strip()
    if not url:
        print("[publish] SUPABASE_DB_URL is not set (.env): nothing published")
        return 99                                              # Airflow: skipped, not failed
    if not re.match(r"^postgres(ql)?://", url):
        print("[publish] SUPABASE_DB_URL must be one connection string that starts with postgresql:// "
              "(in .env: SUPABASE_DB_URL=postgresql://..., the name only once, no quotes or spaces)")
        return 1
    settings = Settings()
    t0 = time.time()
    print("[publish] reading Gold from Trino")
    data = {settings.trino_schema: read_namespace(settings, settings.trino_schema),
            settings.laptops_schema: read_namespace(settings, settings.laptops_schema)}
    phones = data[settings.trino_schema].get("v_latest_prices", (None, []))[1]
    if not phones:
        print("[publish] the phones' v_latest_prices is empty or missing: NOT publishing (the site keeps the last copy)")
        return 1
    if not data[settings.laptops_schema].get("v_latest_prices", (None, []))[1]:
        print("[publish] no laptop prices: the laptops keep their last published copy")
        data.pop(settings.laptops_schema)
    print("[publish] writing to Supabase (one transaction)")
    try:
        write(url, data, os.getenv("SUPABASE_READER_PASSWORD", "").strip() or None)
    except Exception as exc:                                   # never print the connection string or a password
        msg = str(exc)
        for secret in (url, url.split("@")[0].split(":")[-1], os.getenv("SUPABASE_READER_PASSWORD", "")):
            if secret and len(secret) > 3:
                msg = msg.replace(secret, "***")
        msg = re.sub(r'token: "[^"]*"', 'token: "***"', msg)
        print(f"[publish] FAILED, nothing was changed in Supabase: {type(exc).__name__}: {msg}")
        print("[publish] check SUPABASE_DB_URL in .env: Session pooler URI, password with letters and digits only, no [ ]")
        return 1
    cols = [c for c, _ in data[settings.trino_schema]["v_latest_prices"][0]]
    latest = max(str(r[cols.index("dt")]) for r in phones) if "dt" in cols else "?"
    print(f"[publish] done in {time.time() - t0:.0f}s: {sum(len(t) for t in data.values())} tables, latest day {latest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
