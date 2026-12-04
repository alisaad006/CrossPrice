"""Export what the WhatsApp bot needs from Gold into one JSON file (run inside the crossprice-api container).

    docker cp scripts/bot_snapshot.py crossprice-api:/tmp/bot_snapshot.py
    docker exec -w /app -e PYTHONPATH=/app crossprice-api python /tmp/bot_snapshot.py /tmp/snapshot.json

Same GoldRepository and the same DATA_FROM as the website, so the bot and the site show the same prices.
scripts/deploy_bot.ps1 runs this for you.
"""
import json
import sys

from api.config import Settings
from api.db import trino_query
from api.repository import GoldRepository

HISTORY_DAYS = 30


def histories(query, data_from: str | None, keys: set) -> dict:
    """{product_key: [{date, amazon, noon}]}, the same shape as GoldRepository.history, in ONE query."""
    rows = query("SELECT product_key, platform_key, dt, price FROM v_price_history "
                 f"WHERE dt > date_add('day', -{HISTORY_DAYS}, (SELECT max(dt) FROM v_price_history)) "
                 "ORDER BY product_key, dt", ())
    out: dict = {}
    for r in rows:
        day = str(r["dt"])
        if r["product_key"] not in keys or (data_from and day < data_from):
            continue
        points = out.setdefault(r["product_key"], [])
        if not points or points[-1]["date"] != day:
            points.append({"date": day, "amazon": None, "noon": None})
        if r["platform_key"] in ("amazon", "noon"):
            points[-1][r["platform_key"]] = float(r["price"])
    return out


def build(repo: GoldRepository, query, data_from: str | None) -> dict:
    offers = repo.offers()
    return {
        "dt": repo.latest_date(),
        "offers": offers,
        "comparison": repo.comparison(500),
        "history": histories(query, data_from, {o["product_key"] for o in offers}),
    }


def main(path: str) -> None:
    s = Settings()
    query = trino_query(s)
    data = build(GoldRepository(query, s.data_from), query, s.data_from)
    # laptops (2 Dec 2026): the same three things from Gold namespace gold_laptops; a missing namespace leaves them out
    try:
        lq = trino_query(s, s.laptops_schema)
        data["laptops"] = build(GoldRepository(lq, s.data_from), lq, s.data_from)
        print(f"laptops {data['laptops']['dt']}: {len(data['laptops']['offers'])} offers")
    except Exception as exc:  # noqa: BLE001
        print(f"laptops skipped: {exc}")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"), default=str)
    # one line deploy_bot.ps1 -IfChanged compares with the last deploy (both categories' newest day)
    with open(path + ".version", "w", encoding="utf-8") as f:
        f.write(f"{data['dt']}|{(data.get('laptops') or {}).get('dt')}")
    print(f"snapshot {data['dt']}: {len(data['offers'])} offers, {len(data['comparison'])} compared, "
          f"{len(data['history'])} histories -> {path}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/tmp/snapshot.json")
