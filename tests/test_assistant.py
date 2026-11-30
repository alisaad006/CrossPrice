"""CrossPrice assistant: text handling, the from-scratch networks, the answers and /api/ask.
The trained-model tests need api/assistant/model.npz (python -m api.assistant.train); they are skipped without it."""
import os

import numpy as np
import pytest

from api.assistant import nlu
from api.assistant.answer import answer
from api.assistant.data import INTENTS, TAGS, generate
from api.assistant.model import Net, sentence_features, token_features
from api.assistant.text import is_arabic, tokenize

HAS_MODEL = os.path.exists(nlu.MODEL_PATH)
needs_model = pytest.mark.skipif(not HAS_MODEL, reason="run python -m api.assistant.train first")


# ---------------------------------------------------------------- text
@pytest.mark.parametrize("q, toks", [
    ("أرخص آيفون ١٧ برو ماكس ٢٥٦ جيجا؟", ["ارخص", "ايفون", "17", "برو", "ماكس", "256", "جيجا"]),
    ("cheapest iPhone17Pro 256GB under 50k", ["cheapest", "iphone", "17", "pro", "256", "gb", "under", "50", "k"]),
    ("arkhas iphone 15 ta7t 40 alf", ["arkhas", "iphone", "15", "ta7t", "40", "alf"]),
    ("بـ 50,000 جنيه", ["ب", "50000", "جنيه"]),
    ("16e 1TB", ["16", "e", "1", "tb"]),
])
def test_tokenize(q, toks):
    assert tokenize(q) == toks


def test_language():
    assert is_arabic("ارخص ايفون") and not is_arabic("cheapest iphone 15")


# ---------------------------------------------------------------- normalisers
@pytest.mark.parametrize("words, model", [
    (["ايفون", "17", "برو", "ماكس"], "iPhone 17 Pro Max"), (["15", "pro"], "iPhone 15 Pro"), (["16", "e"], "iPhone 16e"),
    (["iphone", "14", "بلس"], "iPhone 14 Plus"), (["iphone", "air"], "iPhone Air"), (["16", "max"], "iPhone 16 Pro Max"),
])
def test_read_model(words, model):
    assert nlu.read_model(words)[0] == model


def test_read_storage_and_price():
    assert nlu.read_storage(["256", "gb"]) == 256 and nlu.read_storage(["1", "tb"]) == 1024
    assert nlu.read_price(["40", "الف"]) == 40000 and nlu.read_price(["35000"]) == 35000 and nlu.read_price(["50", "k"]) == 50000
    assert nlu.read_price(["9"]) == 9000 and nlu.read_price(["999999"]) is None


# ---------------------------------------------------------------- data + network
def test_generated_tags_line_up():
    for ex in generate(300, seed=1):
        assert len(ex["tokens"]) == len(ex["tags"]) and ex["intent"] in INTENTS
        assert all(t in TAGS for t in ex["tags"])


def test_backprop_matches_numeric_gradient():
    net = Net(["a", "b", "c"], emb=6, hidden=5, seed=1)
    feats, y = [[1, 2, 3], [4, 5], [2, 7, 9, 11]], np.array([0, 2, 1])

    def loss():
        p, _ = net.forward(feats)
        return -np.log(p[np.arange(3), y]).mean()
    p, (x, ids, counts, z1, a1) = net.forward(feats)
    d2 = p.copy(); d2[np.arange(3), y] -= 1; d2 /= 3
    g = (a1.T @ d2)[1, 2]
    old = net.p["W2"][1, 2]
    net.p["W2"][1, 2] = old + 1e-3; l1 = loss(); net.p["W2"][1, 2] = old - 1e-3; l2 = loss(); net.p["W2"][1, 2] = old
    assert abs(g - (l1 - l2) / 2e-3) < 1e-4


def test_small_network_learns():
    data = generate(1500, seed=3)
    net = Net(INTENTS, seed=0).fit([sentence_features(d["tokens"]) for d in data], [INTENTS.index(d["intent"]) for d in data], epochs=3)
    pred = net.predict([sentence_features(d["tokens"]) for d in data[:300]]).argmax(1)
    assert np.mean([INTENTS[k] == d["intent"] for k, d in zip(pred, data[:300])]) > 0.9


@needs_model
def test_trained_model_on_hand_written_questions():
    from api.assistant.eval_set import EVAL
    ok = sum(nlu.parse(q)["intent"] == want for q, want, _ in EVAL)
    assert ok / len(EVAL) >= 0.9


# ---------------------------------------------------------------- answers (fake Gold)
OFFERS = [
    dict(product_key="a1", model="iPhone 17 Pro Max", storage="256GB", storage_gb=256, condition="new", source="amazon", store_name="Amazon.eg", price=103500.0, url="u1", image_url=None, dt="2026-11-20"),
    dict(product_key="a1", model="iPhone 17 Pro Max", storage="256GB", storage_gb=256, condition="new", source="noon", store_name="Noon", price=90900.0, url="u2", image_url=None, dt="2026-11-20"),
    dict(product_key="r1", model="iPhone 17 Pro Max", storage="256GB", storage_gb=256, condition="refurbished", source="noon", store_name="Noon", price=77018.0, url="u3", image_url=None, dt="2026-11-20"),
    dict(product_key="b1", model="iPhone 12", storage="128GB", storage_gb=128, condition="refurbished", source="noon", store_name="Noon", price=22671.0, url="u4", image_url=None, dt="2026-11-20"),
    dict(product_key="s1", brand="Samsung", model="Galaxy A56", storage="256GB", storage_gb=256, condition="new", source="amazon", store_name="Amazon.eg", price=21999.0, url="u5", image_url=None, dt="2026-11-20"),
    dict(product_key="s1", brand="Samsung", model="Galaxy A56", storage="256GB", storage_gb=256, condition="new", source="noon", store_name="Noon", price=20499.0, url="u6", image_url=None, dt="2026-11-20"),
    dict(product_key="s2", brand="Samsung", model="Galaxy S25 Ultra", storage="512GB", storage_gb=512, condition="new", source="noon", store_name="Noon", price=69999.0, url="u7", image_url=None, dt="2026-11-20"),
    dict(product_key="x1", brand="Xiaomi", model="Redmi Note 14 Pro", storage="256GB", storage_gb=256, condition="new", source="noon", store_name="Noon", price=15999.0, url="u8", image_url=None, dt="2026-11-20"),
    dict(product_key="x2", brand="Xiaomi", model="Redmi Note 14 Pro+", storage="512GB", storage_gb=512, condition="new", source="amazon", store_name="Amazon.eg", price=21499.0, url="u9", image_url=None, dt="2026-11-20"),
]
for _o in OFFERS:
    _o.setdefault("brand", "Apple")


class FakeRepo:
    def offers(self): return OFFERS
    def comparison(self, limit):
        return [dict(product_key="a1", model="iPhone 17 Pro Max", storage="256GB", storage_gb=256, condition="new", dt="2026-11-20",
                     amazon_price=103500.0, noon_price=90900.0, cheapest_platform="noon", saving=12600.0, saving_pct=12.2)]
    def history(self, key, days):
        return [{"date": "2026-11-18", "amazon": 103500.0, "noon": 92000.0}, {"date": "2026-11-20", "amazon": 103500.0, "noon": 90900.0}]


def parsed(intent, lang="ar", conf=0.99, **ent):
    base = {"model": None, "exact_model": False, "storage_gb": None, "condition": None, "store": None, "max_price": None, "min_price": None}
    base.update(ent)
    return {"question": "q", "intent": intent, "confidence": conf, "entities": base, "lang": lang}


def test_cheapest_prefers_new_and_mentions_refurbished():
    a = answer(parsed("cheapest", model="iPhone 17 Pro Max", exact_model=True), FakeRepo())
    assert "90,900" in a["answer"] and "نون" in a["answer"] and "77,018" in a["answer"]
    assert a["offers"][0]["price"] == 90900.0 and a["context"]["model"] == "iPhone 17 Pro Max"


def test_compare_names_the_cheaper_store():
    a = answer(parsed("compare", lang="en", model="iPhone 17 Pro Max", exact_model=True), FakeRepo())
    assert "cheaper on Noon by EGP 12,600" in a["answer"]


def test_budget_browse_and_nothing_found():
    a = answer(parsed("browse", max_price=30000, brand="Apple"), FakeRepo())
    assert "22,671" in a["answer"] and len(a["offers"]) == 1
    a = answer(parsed("browse", max_price=30000), FakeRepo())            # every brand: 4 phones, cheapest first
    assert len(a["offers"]) == 4 and a["offers"][0]["price"] == 15999.0
    a = answer(parsed("browse", max_price=5000), FakeRepo())
    assert a["offers"] == [] and "مالقيتش" in a["answer"]


def test_follow_up_uses_previous_phone():
    ctx = {"model": "iPhone 17 Pro Max", "exact_model": True, "storage_gb": 256, "condition": "new"}
    a = answer(parsed("history"), FakeRepo(), ctx)
    assert a["history"] and "نزل" in a["answer"]


def test_needs_a_phone_and_other_brands():
    assert "أي موبايل" in answer(parsed("price"), FakeRepo())["answer"]
    p = parsed("cheapest", lang="en", unsupported_brand=True); p["question"] = "cheapest google pixel"
    assert "don't cover that brand" in answer(p, FakeRepo())["answer"]


# ---------------------------------------------------------------- v3.4.0: other brands
def test_model_key_and_resolve():
    from api.assistant.answer import model_key, resolve_model
    assert model_key("Galaxy S25+") == model_key("galaxy s25 plus") == ["galaxy", "s", "25", "plus"]
    assert model_key("Redmi Note 14 Pro+") == ["redmi", "note", "14", "pro", "plus"]
    e = {"model": "Redmi Note 14", "exact_model": False}
    resolve_model(e, OFFERS)
    assert e == {"model": "Redmi Note 14", "exact_model": False}         # family: Note 14 Pro and Note 14 Pro+
    e = {"model": "Galaxy A56", "exact_model": False}
    resolve_model(e, OFFERS)
    assert e["exact_model"] is True


def test_cheapest_of_a_brand_and_of_an_android_model():
    a = answer(parsed("cheapest", lang="en", brand="Samsung"), FakeRepo())
    assert "Galaxy A56" in a["answer"] and "20,499" in a["answer"]
    a = answer(parsed("cheapest", model="Redmi Note 14", brand="Xiaomi"), FakeRepo())
    assert "15,999" in a["answer"] and all(o["model"].startswith("Redmi Note 14") for o in a["offers"])


@needs_model
def test_brand_questions_end_to_end():
    r = nlu.parse("ارخص سامسونج a56")
    assert r["intent"] == "cheapest" and r["entities"]["model"] == "Galaxy A56" and r["entities"]["brand"] == "Samsung"
    a = answer(r, FakeRepo())
    assert "20,499" in a["answer"] and "نون" in a["answer"]
    r = nlu.parse("whats the lowest price on a 16 plus")
    assert r["entities"]["model"] == "iPhone 16 Plus"                     # "a 16" is not a Galaxy A16


def test_deals():
    a = answer(parsed("deals", lang="en"), FakeRepo())
    assert "save EGP 12,600" in a["answer"]


# ---------------------------------------------------------------- endpoint
@needs_model
def test_ask_endpoint():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from api.config import Settings
    from api.main import create_app
    c = TestClient(create_app(FakeRepo(), Settings()))
    r = c.get("/api/ask", params={"q": "ارخص ايفون 17 برو ماكس"})
    assert r.status_code == 200 and r.json()["intent"] == "cheapest" and "90,900" in r.json()["answer"]
    r = c.get("/api/ask", params={"q": "وتاريخ سعره؟", "model": "iPhone 17 Pro Max", "storage_gb": 256, "condition": "new"})
    assert r.json()["intent"] == "history" and r.json()["history"]
    assert c.get("/api/ask", params={"q": ""}).status_code == 422
    assert c.get("/api/ask", params={"q": "x" * 201}).status_code == 422


def test_history_prefers_new_when_no_condition():
    a = answer(parsed("history", model="iPhone 17 Pro Max", exact_model=True), FakeRepo())
    assert "جديد" in a["answer"] and a["offers"][0]["condition"] == "new"


# ---------------------------------------------------------------- v3.3.0: glued words, ensemble, hard set
def test_tokenize_unglues_words():
    from api.assistant.text import tokenize
    assert tokenize("ارخص 15promax") == ["ارخص", "15", "pro", "max"]
    assert tokenize("iphone17promax") == ["iphone", "17", "pro", "max"]
    assert tokenize("ارخص ايفون ١٥ بروماكس") == ["ارخص", "ايفون", "15", "برو", "ماكس"]
    assert tokenize("للايفون اير من وامازون") == ["ايفون", "اير", "من", "امازون"]
    assert tokenize("الماتش ونفس") == ["الماتش", "ونفس"]          # other words keep their letters


@needs_model
def test_between_sets_min_and_max():
    r = nlu.parse("iphones between 30k and 40k")
    assert r["entities"]["max_price"] == 40000 and r["entities"]["min_price"] == 30000


def test_ensemble_saves_and_loads(tmp_path):
    from api.assistant.model import Assistant, Net
    nets = lambda labels: [Net(labels, emb=4, hidden=4, seed=s) for s in (1, 2)]  # noqa: E731
    a = Assistant(nets(INTENTS), nets(TAGS))
    a.save(str(tmp_path / "m.npz"), {})
    b, meta = Assistant.load(str(tmp_path / "m.npz"))
    assert meta["members"] == [2, 2] and len(b.intents) == 2
    toks = ["ارخص", "ايفون", "15"]
    (ia, ca, ta), (ib, cb, tb) = a.predict(toks), b.predict(toks)
    assert ia == ib and ta == tb and abs(ca - cb) < 1e-3        # weights are stored as float16


@needs_model
def test_hard_test_set():
    from api.assistant.eval_hard import TEST
    bad = []
    for q, want_intent, want in TEST:
        r = nlu.parse(q)
        if r["intent"] != want_intent or any(r["entities"].get(k) != v for k, v in want.items()):
            bad.append(q)
    assert len(bad) <= 2, bad          # 100 % today; allow a little room for retraining noise


# ---------------------------------------------------------------- v3.7 (26 Nov 2026)
@pytest.mark.parametrize("words, model", [
    ("بوكو اف 8 برو", "Poco F8 Pro"), ("جالاكسي اس 26 بلس", "Galaxy S26 Plus"), ("هونر اكس 9 سي", "Honor X9c"),
    ("honor x 9 d", "Honor X9d"), ("vivo y 31 d", "Vivo Y31d"), ("realme narzo 50 a", "Realme Narzo 50a"),
    ("oppo reno 14 f", "Oppo Reno 14 F"), ("galaxy a 07 s", "Galaxy A07s"),
])
def test_android_names_with_letters_apart_or_in_arabic(words, model):
    assert nlu.read_android(words.split())[0] == model


def test_two_prices_are_a_range():
    e = nlu.parse("موبايلات هونر من 10 لحد 20 الف")["entities"]
    assert (e["min_price"], e["max_price"], e["brand"]) == (10000, 20000, "Honor")


def test_feminine_and_plural_conditions():
    assert nlu.parse("موبايلات مستعمله")["entities"]["condition"] == "used"
    assert nlu.parse("موبايلات متجدده في امازون")["entities"]["condition"] == "refurbished"


def test_generator_never_produces_a_held_out_phone():
    import random
    from api.assistant.data import ANDROID, synth_model
    from api.assistant.eval_v2 import HELD_OUT_MODELS
    held = {m.lower() for m in HELD_OUT_MODELS}
    assert not any(m.lower() in held for _, m in ANDROID)
    r = random.Random(1)
    assert not any(synth_model(r)[1].lower() in held for _ in range(20000))


def test_trained_model_on_new_question_set():
    from api.assistant.eval_v2 import DEV_V2, TEST_V2
    def score(items):
        ok = 0
        for q, wi, want in items:
            r = nlu.parse(q)
            ok += r["intent"] in (wi if isinstance(wi, tuple) else (wi,)) and all(r["entities"].get(k) == v for k, v in want.items())
        return ok / len(items)
    assert score(DEV_V2) >= 0.95 and score(TEST_V2) >= 0.93


class _BothStores:
    """iPhone 16 128GB new on both stores, Noon EGP 30 cheaper (Gold on 29 Nov, Test report AI-03)."""
    def offers(self):
        return [dict(product_key="a6977672fa0b5961", source=s, store_name=s, model="iPhone 16", brand="Apple",
                     storage="128GB", storage_gb=128, condition="new", price=p, url=f"https://{s}.example/x",
                     image_url=None, dt="2026-11-29", color=None)
                for s, p in (("amazon", 63030.0), ("noon", 63000.0))]

    def comparison(self, limit):
        return []

    def history(self, product_key, days):
        return []


@needs_model
@pytest.mark.parametrize("q", ["Compare iPhone 16 on Amazon and Noon", "قارن ايفون 16 امازون ونون",
                               "iphone 16 amazon or noon"])
def test_compare_naming_both_stores_keeps_both(q):
    """AI-03: naming both stores used to keep only the first one, so the answer said "only on Amazon.eg"."""
    parsed = nlu.parse(q)
    assert parsed["entities"]["store"] is None
    out = answer(parsed, _BothStores())
    assert {o["source"] for o in out["offers"]} == {"amazon", "noon"}
    assert "63,000" in out["answer"] and "63,030" in out["answer"]
    assert ("Noon" in out["answer"] or "نون" in out["answer"]) and "only" not in out["answer"]


@needs_model
def test_one_store_named_still_filters():
    parsed = nlu.parse("ايفون 16 بكام في نون")
    assert parsed["entities"]["store"] == "noon"
    assert {o["source"] for o in answer(parsed, _BothStores())["offers"]} == {"noon"}
