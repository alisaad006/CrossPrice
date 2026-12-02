"""WhatsApp bot (bot/app.py) with a small fake snapshot. Needs the trained assistant (api/assistant/model.npz)."""
import hashlib
import hmac
import json
import os

import pytest

fastapi = pytest.importorskip("fastapi")
if not os.path.exists(os.path.join(os.path.dirname(__file__), "..", "api", "assistant", "model.npz")):
    pytest.skip("assistant model not trained (python -m api.assistant.train)", allow_module_level=True)

from fastapi.testclient import TestClient  # noqa: E402

import bot.app as bot  # noqa: E402


def offer(pk, model, gb, source, price, url):
    return dict(product_key=pk, source=source, store_name={"amazon": "Amazon.eg", "noon": "Noon"}[source],
                source_product_id=pk, title=f"Apple {model} {gb}GB", brand="Apple", model=model, storage=f"{gb}GB",
                storage_gb=gb, color="Black", condition="new", price=price, currency="EGP", stock_status="unknown",
                listings=1, url=url, image_url=None, dt="2026-11-28")


SNAP = {
    "dt": "2026-11-28",
    "offers": [offer("a" * 16, "iPhone 16 Pro", 256, "amazon", 61000.0, "https://www.amazon.eg/dp/B0TEST1"),
               offer("a" * 16, "iPhone 16 Pro", 256, "noon", 59500.0, "https://www.noon.com/egypt-en/N1/p/")],
    "comparison": [dict(product_key="a" * 16, brand="Apple", model="iPhone 16 Pro", storage="256GB", storage_gb=256,
                        condition="new", dt="2026-11-28", amazon_price=61000.0, noon_price=59500.0,
                        cheapest_platform="noon", saving=1500.0, saving_pct=2.5)],
    "history": {},
}


def payload(text, msg_id="wamid.1", sender="201000000000"):
    return {"entry": [{"changes": [{"value": {
        "messages": [{"id": msg_id, "from": sender, "type": "text", "text": {"body": text}}],
        "statuses": []}}]}]}


@pytest.fixture
def client(monkeypatch):
    sent = []
    monkeypatch.setattr(bot, "_snapshot", SNAP)
    monkeypatch.setattr(bot, "_seen", set())
    monkeypatch.setattr(bot, "send_text", lambda to, body: sent.append((to, body)))
    monkeypatch.setenv("WHATSAPP_VERIFY_TOKEN", "secret-word")
    monkeypatch.delenv("WHATSAPP_APP_SECRET", raising=False)
    c = TestClient(bot.app)
    c.sent = sent
    return c


def test_meta_verification(client):
    ok = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "secret-word", "hub.challenge": "42"})
    assert ok.status_code == 200 and ok.text == "42"
    bad = client.get("/webhook", params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "42"})
    assert bad.status_code == 403


def test_answers_a_price_question_with_store_links_and_the_day(client):
    r = client.post("/webhook", json=payload("ارخص ايفون 16 برو 256"))
    assert r.status_code == 200
    (to, body), = client.sent
    assert to == "201000000000"
    assert "59,500" in body and "نون" in body                      # the cheapest store, from the snapshot
    assert "https://www.noon.com/egypt-en/N1/p/" in body and "https://www.amazon.eg/dp/B0TEST1" in body
    assert "2026-11-28" in body


def test_same_message_twice_is_answered_once(client):
    client.post("/webhook", json=payload("hi", msg_id="wamid.X"))
    client.post("/webhook", json=payload("hi", msg_id="wamid.X"))   # Meta retried
    assert len(client.sent) == 1


def test_status_updates_and_pictures(client):
    client.post("/webhook", json={"entry": [{"changes": [{"value": {"statuses": [{"id": "s1", "status": "read"}]}}]}]})
    assert client.sent == []
    client.post("/webhook", json={"entry": [{"changes": [{"value": {"messages": [
        {"id": "m2", "from": "201000000000", "type": "image", "image": {}}]}}]}]})
    assert "CrossPrice" in client.sent[0][1]                        # a picture gets the help text


def test_signature_when_app_secret_is_set(client, monkeypatch):
    monkeypatch.setenv("WHATSAPP_APP_SECRET", "app-secret")
    raw = json.dumps(payload("hi", msg_id="wamid.S")).encode()
    assert client.post("/webhook", content=raw, headers={"x-hub-signature-256": "sha256=bad"}).status_code == 403
    good = "sha256=" + hmac.new(b"app-secret", raw, hashlib.sha256).hexdigest()
    assert client.post("/webhook", content=raw, headers={"x-hub-signature-256": good}).status_code == 200
    assert len(client.sent) == 1


def test_health_shows_the_prices_day(client):
    assert client.get("/").json() == {"ok": True, "prices_date": "2026-11-28", "offers": 2}


def test_laptop_question_uses_the_laptop_snapshot(client, monkeypatch):
    lap = dict(offer("b" * 16, "LOQ Core i7-13650HX RTX 4060 16GB RAM", 512, "noon", 60500.0, "https://www.noon.com/egypt-en/L1/p/"),
               brand="Lenovo")
    monkeypatch.setattr(bot, "_snapshot", {**SNAP, "laptops": {"dt": "2026-12-02", "offers": [lap], "comparison": [], "history": {}}})
    client.post("/webhook", json=payload("ارخص لابتوب جيمنج", msg_id="wamid.L"))
    (_, body), = client.sent
    assert "LOQ" in body and "60,500" in body and "https://www.noon.com/egypt-en/L1/p/" in body
