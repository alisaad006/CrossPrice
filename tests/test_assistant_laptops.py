"""The assistant on laptops (2 Dec 2026): readers, the Gold-name parser, the answers, routing in /api/ask.
The trained-model tests need api/assistant/model.npz trained with the laptop data (domain networks)."""
import pytest

from api.assistant import laptops as L
from api.assistant import nlu
from api.assistant.answer import answer
from api.assistant.text import tokenize

needs_model = pytest.mark.skipif(not __import__("os").path.exists(nlu.MODEL_PATH), reason="run python -m api.assistant.train first")


def _o(key, brand, model, storage, gb, source, price, condition="new"):
    return dict(product_key=key, brand=brand, model=model, storage=storage, storage_gb=gb, condition=condition, source=source,
                store_name="Amazon.eg" if source == "amazon" else "Noon", price=price, url=f"https://{source}/{key}", image_url=None,
                dt="2026-12-02")


LAPTOPS = [
    _o("l1", "Lenovo", "LOQ Core i7-13650HX RTX 4060 16GB RAM", "512GB", 512, "amazon", 62999.0),
    _o("l1", "Lenovo", "LOQ Core i7-13650HX RTX 4060 16GB RAM", "512GB", 512, "noon", 60500.0),
    _o("l2", "HP", "Victus Core i5-13420H RTX 3050 8GB RAM", "512GB", 512, "noon", 38999.0),
    _o("l3", "Apple", "MacBook Air 13 M4 16GB RAM", "256GB", 256, "amazon", 57999.0),
    _o("l3", "Apple", "MacBook Air 13 M4 16GB RAM", "256GB", 256, "noon", 55900.0),
    _o("l4", "Dell", "Latitude Core i5-8250U 8GB RAM", "256GB", 256, "noon", 9999.0, "refurbished"),
    _o("l5", "Dell", "Vostro Core i5-1334U 8GB RAM", "512GB", 512, "amazon", 24500.0),
    _o("l6", "ASUS", "TUF Ryzen 7 7445HS RTX 4050 16GB RAM", "512GB", 512, "amazon", 45999.0),
]


class FakeLaptops:
    def offers(self):
        return [dict(o) for o in LAPTOPS]

    def comparison(self, limit):
        return [dict(product_key="l1", brand="Lenovo", model="LOQ Core i7-13650HX RTX 4060 16GB RAM", storage="512GB", storage_gb=512,
                     condition="new", amazon_price=62999.0, noon_price=60500.0, cheapest_platform="noon", saving=2499.0, saving_pct=4.0),
                dict(product_key="l3", brand="Apple", model="MacBook Air 13 M4 16GB RAM", storage="256GB", storage_gb=256,
                     condition="new", amazon_price=57999.0, noon_price=55900.0, cheapest_platform="noon", saving=2099.0, saving_pct=3.6)]

    def history(self, key, days):
        return [{"date": "2026-12-01", "amazon": 63999.0, "noon": 61000.0}, {"date": "2026-12-02", "amazon": 62999.0, "noon": 60500.0}]


def parsed(intent, lang="ar", conf=0.99, **ent):
    base = {"model": None, "exact_model": False, "brand": None, "storage_gb": None, "condition": None, "store": None,
            "max_price": None, "min_price": None, "family": None, "cpu": None, "gpu": None, "ram_gb": None, "use": None}
    base.update(ent)
    return {"question": "q", "intent": intent, "confidence": conf, "entities": base, "lang": lang, "category": "laptops"}


# ---------------------------------------------------------------- readers
def test_gold_laptop_names_are_read():
    s = L.offer_specs("LOQ Core i7-13650HX RTX 4060 16GB RAM")
    assert s == {"family": "LOQ", "cpu": {"tier": "i7", "num": "13650", "gen": 13}, "gpu": {"kind": "RTX", "num": "4060"}, "ram_gb": 16}
    assert L.offer_specs("MacBook Pro 14 M4 Pro 24GB RAM")["cpu"]["tier"] == "m4 pro"
    assert L.offer_specs("Core i5-1334U 8GB RAM")["family"] is None
    assert L.offer_specs("ROG Ryzen AI MAX+ 395 32GB RAM")["cpu"]["tier"] == "ryzen ai max"
    assert L.offer_specs("ZBook Core i7-8850H Quadro P2000 32GB RAM")["gpu"]["kind"] == "Quadro"
    assert L.offer_specs("Latitude Core i5-1135G7 8GB RAM")["cpu"]["gen"] == 11


@pytest.mark.parametrize("words, want", [
    ("كور اي 7 13620h", {"tier": "i7", "num": "13620", "gen": 13}),
    ("i5 جيل 12", {"tier": "i5", "num": None, "gen": 12}),
    ("رايزن 7", {"tier": "ryzen 7", "num": None, "gen": None}),
    ("core ultra 7 155h", {"tier": "ultra 7", "num": "155", "gen": None}),
    ("m4 pro", {"tier": "m4 pro", "num": None, "gen": None}),
    ("ام 2", {"tier": "m2", "num": None, "gen": None}),
])
def test_read_cpu(words, want):
    assert L.read_cpu(tokenize(words)) == want


def test_read_gpu_ram_family_brand_use():
    assert L.read_gpu(tokenize("ار تي اكس 4060")) == {"kind": "RTX", "num": "4060"}
    assert L.read_gpu(tokenize("كارت شاشه منفصل")) == {"kind": "any", "num": None}
    assert L.read_ram(tokenize("رامات 16")) == 16 and L.read_ram(tokenize("8gb ram")) == 8
    assert L.family_of("ماك بوك اير 15") == "MacBook Air" and L.family_of("لينوفو ليجن") == "Legion"
    assert L.brand_of_text("اتش بي") == "HP" and L.brand_of_text("فيكتوس") == "HP"
    assert L.use_of(tokenize("للجيمنج")) == "gaming" and L.use_of(tokenize("للبرمجه")) == "study"


def test_laptop_words_decide_the_category():
    for q in ("ارخص لابتوب", "macbook air", "i7 rtx 4060", "لينوفو ليجن", "core ultra 7 155h"):
        assert L.is_laptop_question(tokenize(q)), q
    for q in ("ارخص ايفون 15", "سامسونج a56", "vivo y29", "galaxy s25 ultra"):
        assert not L.is_laptop_question(tokenize(q)), q


# ---------------------------------------------------------------- answers
def test_cheapest_gaming_laptop():
    a = answer(parsed("cheapest", use="gaming"), FakeLaptops())
    assert a["category"] == "laptops" and "Victus" in a["answer"] and "38,999" in a["answer"]
    assert all(o["category"] == "laptops" for o in a["offers"]) and a["context"]["category"] == "laptops"


def test_cheapest_prefers_new_and_mentions_refurbished():
    a = answer(parsed("cheapest", lang="en"), FakeLaptops())
    assert "Vostro" in a["answer"] and "Latitude" in a["answer"] and "9,999" in a["answer"]


def test_compare_names_the_cheaper_store():
    a = answer(parsed("compare", lang="en", family="MacBook Air", brand="Apple"), FakeLaptops())
    assert "cheaper on Noon by EGP 2,099" in a["answer"]


def test_specs_filter_and_relax():
    a = answer(parsed("price", cpu={"tier": "i7", "num": None, "gen": 13}, gpu={"kind": "RTX", "num": "4060"}), FakeLaptops())
    assert "LOQ" in a["answer"] and "60,500" in a["answer"] and "62,999" in a["answer"]
    a = answer(parsed("price", lang="en", family="LOQ", ram_gb=32), FakeLaptops())        # no 32GB LOQ: memory relaxed
    assert "LOQ" in a["answer"] and "memory" in a["answer"]


def test_budget_browse_and_nothing_found():
    a = answer(parsed("browse", max_price=40000), FakeLaptops())
    assert len(a["offers"]) == 3 and a["offers"][0]["price"] == 9999.0
    a = answer(parsed("browse", max_price=5000), FakeLaptops())
    assert a["offers"] == [] and "مالقيتش لابتوب" in a["answer"]


def test_follow_up_on_the_same_laptop():
    ctx = {"model": "LOQ Core i7-13650HX RTX 4060 16GB RAM", "exact_model": True, "storage_gb": 512, "condition": "new",
           "category": "laptops"}
    a = answer(parsed("history"), FakeLaptops(), ctx)
    assert a["history"] and "نزل" in a["answer"] and "LOQ" in a["answer"]


def test_needs_a_laptop_and_deals():
    assert "أي لابتوب" in answer(parsed("price"), FakeLaptops())["answer"]
    a = answer(parsed("deals", lang="en"), FakeLaptops())
    assert "save EGP 2,499" in a["answer"]
    a = answer(parsed("deals", lang="en", family="MacBook Air"), FakeLaptops())
    assert "MacBook" in a["answer"] and "LOQ" not in a["answer"]


def test_other_becomes_browse_for_laptops():
    a = answer(parsed("other"), FakeLaptops())
    assert a["intent"] == "browse" and a["offers"]


# ---------------------------------------------------------------- trained model
@needs_model
def test_trained_model_on_laptop_questions():
    from api.assistant.eval_laptops import DEV_LAPTOPS, TEST_LAPTOPS, check
    model = nlu.get_model()
    good = sum(check(nlu.parse(q, model), i, w) for q, i, w in DEV_LAPTOPS + TEST_LAPTOPS)
    assert good / len(DEV_LAPTOPS + TEST_LAPTOPS) >= 0.9


@needs_model
def test_parse_laptop_end_to_end():
    r = nlu.parse("ارخص لابتوب لينوفو ليجن i7 rtx 4060 رام 16")
    e = r["entities"]
    assert r["category"] == "laptops" and r["intent"] == "cheapest"
    assert e["family"] == "Legion" and e["brand"] == "Lenovo" and e["cpu"]["tier"] == "i7" and e["gpu"]["num"] == "4060"
    assert e["ram_gb"] == 16
    assert nlu.parse("ارخص ايفون 15 برو")["category"] == "mobiles"


@needs_model
def test_ask_routes_laptops_to_the_laptops_repo():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from api.config import Settings
    from api.main import create_app

    class NoPhones:
        def offers(self): raise AssertionError("a laptop question must not read the phones")

    c = TestClient(create_app(NoPhones(), Settings(), laptops=FakeLaptops()))
    r = c.get("/api/ask", params={"q": "ارخص لابتوب جيمنج"}).json()
    assert r["category"] == "laptops" and "Victus" in r["answer"]
    ctx = r["context"]
    r = c.get("/api/ask", params={"q": "وتاريخ سعره؟", "model": ctx["model"], "storage_gb": ctx["storage_gb"],
                                  "condition": ctx["condition"], "category": "laptops"}).json()
    assert r["category"] == "laptops" and r["intent"] == "history"
