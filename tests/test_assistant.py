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
]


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
    a = answer(parsed("browse", max_price=30000), FakeRepo())
    assert "22,671" in a["answer"] and len(a["offers"]) == 1
    a = answer(parsed("browse", max_price=5000), FakeRepo())
    assert a["offers"] == [] and "مالقيتش" in a["answer"]


def test_follow_up_uses_previous_phone():
    ctx = {"model": "iPhone 17 Pro Max", "exact_model": True, "storage_gb": 256, "condition": "new"}
    a = answer(parsed("history"), FakeRepo(), ctx)
    assert a["history"] and "نزل" in a["answer"]


def test_needs_a_phone_and_other_brands():
    assert "أي موبايل" in answer(parsed("price"), FakeRepo())["answer"]
    p = parsed("price", lang="en"); p["question"] = "samsung s24 price"
    assert "iPhone prices only" in answer(p, FakeRepo())["answer"]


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
