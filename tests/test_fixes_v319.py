"""Fixes from the full test of 3-4 Dec 2026 (v3.19.0): model resolution across brands, questions outside phones and
laptops, unknown models, "ب 500 جنيه", wording, case-insensitive ?category=, the /ask rate limit."""
import pytest

from api.assistant import nlu
from api.assistant.answer import answer, resolve_model

needs_model = pytest.mark.skipif(not __import__("os").path.exists(nlu.MODEL_PATH), reason="run python -m api.assistant.train first")


def _o(model, brand, price, source="noon", key=None):
    return dict(product_key=key or model, brand=brand, model=model, storage="256GB", storage_gb=256, condition="new", source=source,
                store_name="Noon" if source == "noon" else "Amazon.eg", price=price, url="u", image_url=None, dt="2026-12-03")


OFFERS = [_o("Realme 16", "Realme", 9999.0), _o("iPhone 16", "Apple", 41999.0), _o("iPhone 16", "Apple", 41999.0, "amazon"),
          _o("iPhone 16 Pro", "Apple", 55000.0)]


class Repo:
    def offers(self): return [dict(o) for o in OFFERS]
    def comparison(self, limit): return []
    def history(self, key, days): return []


def parsed(intent, lang="ar", **ent):
    base = {"model": None, "exact_model": False, "brand": None, "storage_gb": None, "condition": None, "store": None,
            "max_price": None, "min_price": None}
    base.update(ent)
    return {"question": "q", "tokens": [], "intent": intent, "confidence": 0.99, "entities": base, "lang": lang, "category": "mobiles"}


def test_resolve_model_keeps_the_brand():
    for _ in range(5):                                   # used to depend on set order: iPhone 16 or Realme 16
        e = {"model": "iPhone 16", "exact_model": False, "brand": "Apple"}
        resolve_model(e, OFFERS)
        assert e["model"] == "iPhone 16" and e["exact_model"] is True
    e = {"model": "16", "exact_model": False, "brand": "Realme"}
    resolve_model(e, OFFERS)
    assert e["model"] == "Realme 16"


def test_same_price_on_both_stores_does_not_say_save_zero():
    a = answer(parsed("cheapest", lang="en", model="iPhone 16", exact_model=True, brand="Apple"), Repo())
    assert "same price" in a["answer"] and "save EGP 0" not in a["answer"]
    a = answer(parsed("cheapest", model="iPhone 16", exact_model=True, brand="Apple"), Repo())
    assert "نفس السعر" in a["answer"] and "توفّر 0" not in a["answer"]


def test_phone_answers_carry_their_category():
    assert answer(parsed("deals", lang="en"), Repo())["category"] == "mobiles"


def test_unknown_model_says_not_found():
    a = answer(parsed("cheapest", brand="Apple", unknown_model="ايفون 99"), Repo())
    assert "مالقيتش" in a["answer"] and a["offers"] == []


def test_price_with_pounds_is_not_thousands():
    assert nlu.read_price(["500", "جنيه"]) == 500
    assert nlu.read_price(["500"]) == 500000                    # "تحت 500" alone still means 500 thousand
    assert nlu.read_price(["5000"]) == 5000
    assert nlu.read_price(["20", "الف"]) == 20000
    assert nlu.read_price(["20"]) == 20000


def test_unsupported_product_words():
    assert nlu.unsupported_product(["ارخص", "تابلت"]) == "tablet"
    assert nlu.unsupported_product(["سعر", "airpods"]) == "headphones"
    assert nlu.unsupported_product(["موبايل", "بكاميرا", "حلوه"]) is None
    assert nlu.unsupported_product(["كارت", "شاشه", "لابتوب"]) is None


def test_special_answers():
    from api.assistant.answer import special_answer
    p = parsed("other", lang="en"); p["special"] = "thanks"
    assert "welcome" in special_answer(p)["answer"]
    p = parsed("cheapest"); p["special"] = "unsupported_product"; p["entities"]["unsupported_product"] = "tablet"
    assert "التابلت" in special_answer(p)["answer"]
    p = parsed("browse", lang="en"); p["special"] = "nonsense"
    a = answer(p, Repo())
    assert "didn't understand" in a["answer"] and a["offers"] == []


@needs_model
@pytest.mark.parametrize("q,special", [("شكرا", "thanks"), ("thanks", "thanks"), ("ارخص تابلت", "unsupported_product"),
                                        ("ارخص سماعة ايربودز", "unsupported_product"), ("asdkjh qwe zzz", "nonsense"),
                                        ("ارخص ايفون 15", None), ("لابتوب جيمنج تحت 40 الف", None)])
def test_special_questions_end_to_end(q, special):
    assert nlu.parse(q).get("special") == special


@needs_model
def test_unknown_iphone_and_laptop_pounds_end_to_end():
    r = nlu.parse("ارخص ايفون 99")
    assert r["entities"].get("unknown_model") and not r["entities"]["model"]
    r = nlu.parse("ارخص لابتوب ب 500 جنيه")
    assert r["category"] == "laptops" and r["entities"]["max_price"] == 500


def test_category_is_case_insensitive_and_ask_is_rate_limited():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from api.config import Settings
    from api.main import RateLimiter, create_app
    from tests.test_api import FakeGold
    from api.repository import GoldRepository
    c = TestClient(create_app(GoldRepository(FakeGold()), Settings(), laptops=GoldRepository(FakeGold())))
    assert c.get("/api/offers?category=LAPTOPS").status_code == 200
    assert c.get("/api/offers?category=Mobiles").status_code == 200
    lim = RateLimiter(3)
    assert [lim.allow("a") for _ in range(4)] == [True, True, True, False]
    assert lim.allow("b")
