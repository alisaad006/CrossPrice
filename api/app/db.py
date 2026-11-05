import trino


def query(sql, params=None):
    conn = trino.dbapi.connect(
        host="localhost", port=8080, user="api", catalog="iceberg"
    )
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()
