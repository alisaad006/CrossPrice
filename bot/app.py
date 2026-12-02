"""CrossPrice WhatsApp bot (WhatsApp Cloud API webhook), hosted on Vercel so it answers while the PC is off.

It understands the question with the same assistant model as the website (api/assistant) and answers from
snapshot.json: today's offers, store comparison and 30-day history, exported from Gold by
scripts/deploy_bot.ps1 after the daily pipeline. Every number comes from that snapshot.

Deployed as main.py of a small folder (assistant/, transform/, snapshot.json) by scripts/deploy_bot.ps1.
Webhook (Meta > WhatsApp > Configuration):  https://<project>.vercel.app/webhook
Environment (set by deploy_bot.ps1 from .env, never in git):
  WHATSAPP_TOKEN         access token that may send messages
  WHATSAPP_PHONE_ID      the bot number's Phone Number ID
  WHATSAPP_VERIFY_TOKEN  any word; the same word goes in Meta's "Verify token" box
  WHATSAPP_APP_SECRET    optional: App secret, to check that a request really comes from Meta
Docs: docs/whatsapp_bot.md
"""
import hashlib
import hmac
import json
import logging
import os
import sys
import urllib.error
import urllib.request

from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse, PlainTextResponse

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.dirname(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)

try:                                   # on Vercel: deploy_bot.ps1 copies api/assistant to ./assistant
    from assistant import nlu
    from assistant.answer import STORE, answer
except ImportError:                    # in the repo (tests)
    from api.assistant import nlu
    from api.assistant.answer import STORE, answer

log = logging.getLogger("crossprice.bot")
GRAPH = "https://graph.facebook.com/v25.0"
SNAPSHOT = os.getenv("BOT_SNAPSHOT") or os.path.join(HERE, "snapshot.json")
MAX_LEN = 1500                       # WhatsApp allows 4096; short answers read better on a phone
_seen: set[str] = set()              # message ids already answered (Meta retries when we are slow)
_snapshot: dict | None = None


def snapshot() -> dict:
    global _snapshot
    if _snapshot is None:
        with open(SNAPSHOT, encoding="utf-8") as f:
            _snapshot = json.load(f)
    return _snapshot


class SnapshotRepo:
    """The three GoldRepository calls answer() needs, served from snapshot.json."""

    def __init__(self, data: dict):
        self.data = data

    def offers(self) -> list[dict]:
        return self.data["offers"]

    def comparison(self, limit: int) -> list[dict]:
        return self.data["comparison"][: int(limit)]

    def history(self, product_key: str, days: int) -> list[dict]:
        return self.data.get("history", {}).get(product_key, [])[-int(days):]


def reply_for(text: str, data: dict) -> str:
    """Question -> the WhatsApp message to send back."""
    text = (text or "").strip()[:200]
    if not text:
        return HELP_AR
    parsed = nlu.parse(text)
    laptops = parsed.get("category") == "laptops" and data.get("laptops")
    out = answer(parsed, SnapshotRepo(data["laptops"] if laptops else data))     # laptops: since 2 Dec 2026
    lang = out.get("lang", "ar")
    msg = out.get("answer") or (HELP_AR if lang == "ar" else HELP_EN)
    links, seen = [], set()
    for o in out.get("offers", []):
        url = o.get("url")
        if url and url not in seen and o.get("source") in STORE:
            seen.add(url)
            links.append(f"{STORE[o['source']][lang]}: {url}")
        if len(links) == 2:
            break
    if links:
        msg += "\n\n" + ("اشتري من هنا:" if lang == "ar" else "Buy here:") + "\n" + "\n".join(links)
    day = data.get("dt")
    if day:
        msg += "\n\n" + (f"الأسعار بتاريخ {day} · CrossPrice" if lang == "ar" else f"Prices as of {day} · CrossPrice")
    return msg[:MAX_LEN]


HELP_AR = ("أهلًا! أنا بوت CrossPrice: بقارن أسعار الموبايلات واللابتوبات بين أمازون ونون.\n"
           "اسألني مثلًا:\n• أرخص آيفون 16 برو 256\n• سامسونج A56 بكام؟\n• أرخص لابتوب جيمنج RTX 4060\n• ماك بوك اير M4 أمازون ولا نون؟")
HELP_EN = ("Hi! I'm the CrossPrice bot: I compare phone and laptop prices on Amazon.eg and Noon.\n"
           "Try: cheapest iPhone 16 Pro 256 · how much is the Galaxy A56? · cheapest gaming laptop · MacBook Air M4 price")


def incoming(payload: dict) -> list[tuple[str, str, str]]:
    """(message id, sender, text) for every user message in a webhook payload; status updates are skipped."""
    found = []
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for m in change.get("value", {}).get("messages", []) or []:
                body = m.get("text", {}).get("body", "") if m.get("type") == "text" else ""
                found.append((m.get("id", ""), m.get("from", ""), body))
    return found


def send_text(to: str, body: str) -> None:
    req = urllib.request.Request(
        f"{GRAPH}/{os.environ['WHATSAPP_PHONE_ID']}/messages",
        data=json.dumps({"messaging_product": "whatsapp", "to": to, "type": "text",
                         "text": {"body": body, "preview_url": False}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['WHATSAPP_TOKEN']}", "Content-Type": "application/json"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            r.read()
        print(f"[bot] replied to ...{to[-4:]}")
    except urllib.error.HTTPError as e:     # Meta says why: expired token, number not in the test list, ...
        print(f"[bot] send failed {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")
        raise


def signature_ok(raw: bytes, header: str | None) -> bool:
    secret = os.getenv("WHATSAPP_APP_SECRET", "")
    if not secret:
        return True                    # not configured: accept (the test number only talks to 5 known phones)
    want = "sha256=" + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return bool(header) and hmac.compare_digest(want, header)


app = FastAPI(title="CrossPrice WhatsApp bot", docs_url=None, redoc_url=None)


@app.get("/")
def health():
    try:
        d = snapshot()
        return {"ok": True, "prices_date": d.get("dt"), "offers": len(d.get("offers", []))}
    except Exception:
        return {"ok": False}


PRIVACY = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>CrossPrice bot privacy policy</title></head><body style="font:16px/1.6 system-ui,sans-serif;max-width:720px;margin:40px auto;padding:0 16px">
<h1>CrossPrice WhatsApp bot: privacy policy</h1>
<p>CrossPrice is a student data-engineering project that compares public phone prices on Amazon.eg and Noon.</p>
<h2>What the bot receives</h2>
<p>When you message the bot, WhatsApp (Meta) sends it your phone number and the text of your message.</p>
<h2>What it does with it</h2>
<p>It reads the question, looks up today's public prices and sends one reply to your number. That is all.</p>
<h2>What it keeps</h2>
<p>Nothing is saved in a database. Messages are not stored, shared or sold. The hosting service (Vercel) keeps
short technical logs that show only the last four digits of a number, and deletes them after a short time.</p>
<h2>Your choices</h2>
<p>Stop messaging the bot at any time. To ask about your data, contact the project owner on GitHub:
<a href="https://github.com/alisaad006/CrossPrice">github.com/alisaad006/CrossPrice</a>.</p>
</body></html>"""


@app.get("/privacy", response_class=HTMLResponse)
def privacy():
    """Privacy policy page: Meta asks for one before the app can be published (and receive real messages)."""
    return PRIVACY


@app.get("/webhook")
def verify(request: Request):
    """Meta calls this once when you press "Verify and save"."""
    q = request.query_params
    if q.get("hub.mode") == "subscribe" and q.get("hub.verify_token") == os.getenv("WHATSAPP_VERIFY_TOKEN") \
            and os.getenv("WHATSAPP_VERIFY_TOKEN"):
        return PlainTextResponse(q.get("hub.challenge", ""))
    return PlainTextResponse("forbidden", status_code=403)


@app.post("/webhook")
async def receive(request: Request):
    raw = await request.body()
    if not signature_ok(raw, request.headers.get("x-hub-signature-256")):
        return Response(status_code=403)
    try:
        payload = json.loads(raw or b"{}")
    except ValueError:
        return Response(status_code=400)
    found = incoming(payload)
    print(f"[bot] webhook: {len(found)} message(s)")
    for msg_id, sender, text in found:
        if not sender or msg_id in _seen:
            continue
        _seen.add(msg_id)
        try:
            body = reply_for(text, snapshot()) if text else HELP_AR
            send_text(sender, body)
        except Exception as exc:
            print(f"[bot] could not answer {msg_id}: {type(exc).__name__}: {exc}")
    return {"ok": True}                # always 200, so Meta does not keep retrying
