"""Question → intent + entities.  The trained model finds WHAT is asked and WHICH words are the phone,
storage, condition, store and budget; small normalisers turn those words into clean values."""
import os, re
from .text import tokenize, is_arabic
from . import vocab as V
from . import laptops as L
from .model import Assistant

MODEL_PATH = os.path.join(os.path.dirname(__file__), "model.npz")
FRANCO = {"arkhas", "eh", "3ayez", "fein", "bkam", "se3r", "kam", "wala", "mnen", "a4tery", "ta7t", "alf", "ageeb", "ma3aya", "3andoko",
          "ezayak", "shokran", "a2al", "le7ad", "gedid", "mosta3mal", "3orood", "akbar", "tawfeer", "nezel", "tele3", "se3ro"}
_model = None


def get_model():
    global _model
    if _model is None:
        _model, _ = Assistant.load(MODEL_PATH)
    return _model


def spans(tokens, tags):
    out, cur, kind = [], [], None
    for t, g in zip(tokens, tags):
        if g.startswith("B-") or (g.startswith("I-") and g[2:] != kind):
            if cur: out.append((kind, cur))
            cur, kind = [t], g[2:]
        elif g.startswith("I-"):
            cur.append(t)
        else:
            if cur: out.append((kind, cur))
            cur, kind = [], None
    if cur: out.append((kind, cur))
    return out


_ANDROID_LINE = {"galaxy": "Samsung", "samsung": "Samsung", "redmi": "Xiaomi", "poco": "Xiaomi", "xiaomi": "Xiaomi",
                 "oppo": "Oppo", "reno": "Oppo", "find": "Oppo", "huawei": "Huawei", "nova": "Huawei", "pura": "Huawei",
                 "mate": "Huawei", "honor": "Honor", "magic": "Honor", "realme": "Realme", "narzo": "Realme",
                 "vivo": "Vivo", "infinix": "Infinix", "hot": "Infinix", "smart": "Infinix",
                 "fold": "Samsung", "flip": "Samsung"}
_BRAND_FIRST_WORD = {"Samsung": "samsung galaxy", "Xiaomi": "", "Oppo": "oppo", "Huawei": "huawei", "Honor": "honor",
                     "Realme": "realme", "Vivo": "vivo", "Infinix": "infinix"}


def read_android(words):
    """'ريدمي نوت 14 برو plus' -> ('Redmi Note 14 Pro+', 'Xiaomi'); 'a 56' -> ('Galaxy A56', 'Samsung').
    Uses the same naming rules as Silver (transform/cleaning.py), so the name matches the warehouse."""
    from transform.cleaning import _android_model
    lat = [V.AR_TO_LAT.get(w, V.LETTER_AR.get(w, w)) for w in words]   # "اس 26" -> "s 26" (only inside a model name)
    brand = next((_ANDROID_LINE[w] for w in lat if w in _ANDROID_LINE), None)
    text = " ".join(lat)
    if brand is None and re.search(r"(?:^|\s)[asmz]\d{2}\b", text):
        brand = "Samsung"                                   # "a56", "s25 ultra" with no brand word (glued only: "on a 16 plus" is an iPhone)
    if brand is None:
        return None, None
    text = re.sub(r"\b([a-z]) (\d{1,3})\b", r"\1\2", text)              # "f 8" -> "f8", "x 9" -> "x9" (letters typed apart)
    text = re.sub(r"\b([a-z]{1,2}\d{1,3}) ([a-ei-y])\b(?!\s*\d)", r"\1\2", text)   # "x9 d" -> "x9d", "y31 d" -> "y31d"
    text = re.sub(r"\bpro plus\b", "pro+", text)
    text = re.sub(r"\b(\d+)\s*([acdistxe])\b(?!\s*\d)", r"\1\2", text)    # "15 c" -> "15c", "13 i" -> "13i" (not Reno 14 F)
    first = _BRAND_FIRST_WORD[brand]
    text = re.sub(r"\b([asmz])(\d{2})\b", r"\1 \2", text)
    title = f"{first} {text}" if first and not text.startswith(first.split()[0]) else text
    if brand == "Samsung" and "galaxy" not in title:
        title = title.replace("samsung", "samsung galaxy", 1)
    return _android_model(title, brand), brand


def brand_of(tokens):
    """The brand a question names anywhere ("ارخص سامسونج", "redmi note 14"), or None."""
    for t in tokens:
        if t in V.BRAND_WORDS:
            return V.BRAND_WORDS[t]
    return None


def read_model(words):
    num, extra = None, []
    for w in words:
        if re.fullmatch(r"1[1-8]", w): num = w
        elif re.fullmatch(r"1[1-8]e", w): num = w[:-1]; extra.append("e")
        elif w in V.VARIANT_READ: extra.append(V.VARIANT_READ[w])
    if num is None:
        for name in ("Air", "Duo", "SE"):
            if name in extra: return f"iPhone {name}", True
        return None, False
    name = f"iPhone {num}" + ("e" if "e" in extra else "")
    if "Pro" in extra or "Max" in extra: name += " Pro"
    if "Max" in extra: name += " Max"
    elif "Plus" in extra: name += " Plus"
    elif "mini" in extra: name += " mini"
    return name, name in V.MODELS


def read_storage(words):
    for i, w in enumerate(words):
        if w.isdigit():
            n = int(w)
            if n in (1, 2) and (i + 1 < len(words) and words[i + 1] in V.TB_WORDS): return n * 1024
            if n in (1, 2): return n * 1024
            if n in (64, 128, 256, 512): return n
    return None


CURRENCY_WORDS = {"جنيه", "جنية", "جنيهات", "ج", "egp", "le", "pound", "pounds", "gneh", "geneh", "genih"}


def read_price(words):
    nums = [int(w) for w in words if w.isdigit()]
    if not nums: return None
    v = nums[0]
    thousand = any(w in V.THOUSAND_WORDS for w in words)
    if v < 1000 and not thousand and any(w in CURRENCY_WORDS for w in words):
        return v if v >= 1 else None          # "ب 500 جنيه" is 500 pounds, not 500,000 (4 Dec 2026)
    if thousand or v < 1000:
        v *= 1000
    return v if 1000 <= v <= 500000 else None


# 4 Dec 2026: questions the networks cannot answer well on their own
THANKS = {"شكرا", "شكرًا", "متشكر", "متشكرين", "تسلم", "تسلمي", "مرسي", "thanks", "thank", "thx", "merci", "shokran", "tslam"}
UNSUPPORTED_PRODUCTS = {
    "تابلت": "tablet", "تابلات": "tablet", "tablet": "tablet", "tablets": "tablet", "ipad": "tablet", "ايباد": "tablet", "اي باد": "tablet",
    "سماعه": "headphones", "سماعات": "headphones", "ايربودز": "headphones", "airpods": "headphones", "headphones": "headphones",
    "earbuds": "headphones", "headset": "headphones", "هيدفون": "headphones",
    "ساعه": "watch", "ساعات": "watch", "watch": "watch", "smartwatch": "watch",
    "تلفزيون": "tv", "تليفزيون": "tv", "tv": "tv", "شاشه": "tv", "monitor": "tv", "شاحن": "accessory", "charger": "accessory",
    "جراب": "accessory", "كفر": "accessory", "case": "accessory", "cover": "accessory", "باور": "accessory", "powerbank": "accessory",
    "بلايستيشن": "console", "playstation": "console", "ps5": "console", "xbox": "console", "كاميرا": "camera", "camera": "camera",
}


def unsupported_product(tokens):
    """The thing asked about is not a phone or a laptop ("ارخص تابلت", "airpods بكام"); camera / screen words
    that describe a phone or a laptop ("موبايل بكاميرا حلوة", "كارت شاشه") do not count."""
    toks = set(tokens)
    if toks & ({"موبايل", "تليفون", "phone", "لابتوب", "laptop", "لاب", "كارت", "بكاميرا"} | PHONE_WORDS):
        return None
    for t in tokens:
        if t in UNSUPPORTED_PRODUCTS:
            if t in ("ساعه",) and not (toks & {"ارخص", "سعر", "بكام", "سمارت", "smart", "cheapest"}):
                continue                      # "الساعة كام" is the time
            return UNSUPPORTED_PRODUCTS[t]
    return None


_KNOWN = None


def known_words():
    """Every word of the training questions (built once from the same generator, a second or two)."""
    global _KNOWN
    if _KNOWN is None:
        from .data import generate
        _KNOWN = {t for ex in generate(6000, seed=11) for t in ex["tokens"]}
    return _KNOWN


def looks_like_nonsense(tokens, ent):
    """No product, number or word the assistant was trained on: 'asdkjh qwe zzz', 'drop table x'."""
    if not tokens or any(v for k, v in ent.items() if k not in ("exact_model", "unsupported_brand") and v):
        return False
    known = known_words()
    content = [t for t in tokens if not t.isdigit()]
    if not content:
        return False
    return sum(t in known for t in content) / len(content) < 0.5


def stores_named(tokens) -> set:
    """Every store the question names; "ونون" / "وامازون" count too (Arabic "and" written onto the word)."""
    found = set()
    for t in tokens:
        for w in (t, t[1:] if t.startswith("و") else None):
            if w and V.STORE_READ.get(w):
                found.add(V.STORE_READ[w])
    return found


PHONE_WORDS = {"موبايل", "موبايلات", "تليفون", "تليفونات", "فون", "phone", "phones", "mobile", "mobiles", "iphone", "ايفون", "ايفونات",
               "mobilat", "galaxy", "جالاكسي", "redmi", "ريدمي"}


def category_of(tokens, model, context_category=None, tags=()):
    """phones or laptops? A laptop word decides at once; otherwise the trained domain networks; a follow-up with
    no product words of its own ("وبكام في نون؟") stays in the category of the previous answer."""
    if L.is_laptop_question(tokens):
        return "laptops", 1.0
    if set(tokens) & PHONE_WORDS:
        return "mobiles", 1.0
    label, p = model.predict_domain(tokens)
    if label == "laptops" and p >= 0.6:
        return "laptops", p
    names_a_product = any(t.endswith("MODEL") for t in tags) or brand_of(tokens)
    if context_category == "laptops" and not names_a_product:
        return "laptops", p
    return "mobiles", (p if label == "mobiles" else 1 - p)


def _parse_laptop(tokens, tags, ent):
    """MODEL words are a brand and/or family here; CPU, GPU and RAM words are read too."""
    ent.update(family=None, cpu=None, gpu=None, ram_gb=None, use=L.use_of(tokens))
    prices = []
    for kind, words in spans(tokens, tags):
        text = " ".join(words)
        if kind == "MODEL" and ent["family"] is None:
            ent["family"] = L.family_of(text)
            ent["brand"] = L.brand_of_text(text) or ent["brand"]
        elif kind == "CPU" and ent["cpu"] is None:
            ent["cpu"] = L.read_cpu(words)
            if ent["cpu"] is None:
                ent["unknown_spec"] = " ".join(words)      # "m9": no such chip; the answer says so
        elif kind == "GPU" and ent["gpu"] is None:
            ent["gpu"] = L.read_gpu(words)
        elif kind == "RAM" and ent["ram_gb"] is None:
            ent["ram_gb"] = L.read_ram(words)
        elif kind == "STORAGE" and ent["storage_gb"] is None:
            gb = read_storage(words)
            if gb is None:
                small = L.read_ram(words)               # "16 جيجا" read as storage: on a laptop that is the memory
                if small and ent["ram_gb"] is None: ent["ram_gb"] = small
            ent["storage_gb"] = gb
        elif kind == "COND" and ent["condition"] is None:
            ent["condition"] = next((V.COND_READ[w] for w in words if w in V.COND_READ), None)
        elif kind == "STORE" and ent["store"] is None:
            ent["store"] = next((V.STORE_READ[w] for w in words if V.STORE_READ.get(w)), None)
        elif kind == "PRICE":
            v = read_price(words)
            if v:
                prices.append(v)
                i = tokens.index(words[0])
                before = set(tokens[max(0, i - 3):i])
                low = before & V.MIN_WORDS or (before & V.BETWEEN_WORDS and ent["min_price"] is None)
                ent["min_price" if low else "max_price"] = v
    # words the tagger missed: the rule readers look at the whole question (no numbers taken from a price)
    text = " ".join(tokens)
    if ent["family"] is None:
        ent["family"] = L.family_of(text)
    if ent["brand"] is None:
        ent["brand"] = L.brand_of_text(text)
    if ent["cpu"] is None:
        c = L.read_cpu([t for t in tokens if not (t.isdigit() and len(t) >= 4)])
        if c and c.get("tier"): ent["cpu"] = {"tier": c["tier"], "num": None, "gen": c.get("gen")}
    if ent["gpu"] is None:
        import re as _re
        m = _re.search(r"\b(rtx|gtx)\s*(\d{3,4})?\b", text)
        if m: ent["gpu"] = {"kind": m.group(1).upper(), "num": m.group(2)}
    if len(stores_named(tokens)) >= 2:
        ent["store"] = None
    if len(prices) >= 2 and ent["min_price"] is None:
        lo, hi = min(prices[:2]), max(prices[:2])
        if lo < hi:
            ent["min_price"], ent["max_price"] = lo, hi
    ent["model"] = ent["family"]          # what the answer and the follow-up context call "the product"
    return ent


def parse(question: str, model: Assistant = None, context_category: str = None):
    tokens = tokenize(question)[:40]
    model = model or get_model()
    intent, conf, tags = model.predict(tokens)
    ent = {"model": None, "exact_model": False, "brand": None, "storage_gb": None, "condition": None, "store": None,
           "max_price": None, "min_price": None}
    category, cat_conf = category_of(tokens, model, context_category, tags)
    if category == "laptops":
        _parse_laptop(tokens, tags, ent)
        ent["unsupported_brand"] = False
        lang = "ar" if is_arabic(question) or (set(tokens) & FRANCO) else "en"
        return _special({"question": question, "tokens": tokens, "tags": tags, "intent": intent, "confidence": round(conf, 3),
                         "entities": ent, "lang": lang, "category": "laptops", "category_confidence": round(cat_conf, 3)})
    prices = []
    for kind, words in spans(tokens, tags):
        if kind in ("CPU", "GPU", "RAM") and ent["model"] is None and any(any(c.isdigit() for c in w) for w in words):
            kind = "MODEL"                 # a laptop-part tag inside a phone question ("سامسونج m55"): read it as the phone
        if kind == "MODEL" and ent["model"] is None:
            android, brand = read_android(words)
            if not android:                # the brand word sat outside the tagged words: "جالكسي | اس 26 بلس"
                named = brand_of(tokens)
                lead = next((t for t in tokens if V.BRAND_WORDS.get(t) == named), None) if named and named != "Apple" else None
                if lead and lead not in words:
                    android, brand = read_android([lead] + list(words))
            if android:
                ent["model"], ent["exact_model"], ent["brand"] = android, False, brand
            else:
                ent["model"], ent["exact_model"] = read_model(words)
                if ent["model"] is None and any(w.isdigit() for w in words):
                    ent["unknown_model"] = " ".join(words)      # "ايفون 99": a phone that does not exist
        elif kind == "STORAGE" and ent["storage_gb"] is None:
            ent["storage_gb"] = read_storage(words)
        elif kind == "COND" and ent["condition"] is None:
            ent["condition"] = next((V.COND_READ[w] for w in words if w in V.COND_READ), None)
        elif kind == "STORE" and ent["store"] is None:
            ent["store"] = next((V.STORE_READ[w] for w in words if V.STORE_READ.get(w)), None)
        elif kind == "PRICE":
            v = read_price(words)
            if v:
                prices.append(v)
                i = tokens.index(words[0])
                before = set(tokens[max(0, i - 3):i])
                low = before & V.MIN_WORDS or (before & V.BETWEEN_WORDS and ent["min_price"] is None)
                ent["min_price" if low else "max_price"] = v
    if len(stores_named(tokens)) >= 2:   # "Amazon and Noon", "امازون ونون": both stores, so no store filter
        ent["store"] = None
    if len(prices) >= 2 and ent["min_price"] is None:          # "من 10 لحد 20 الف", "from 5k to 8k": a range
        lo, hi = min(prices[:2]), max(prices[:2])
        if lo < hi:
            ent["min_price"], ent["max_price"] = lo, hi
    if ent["brand"] is None:
        ent["brand"] = brand_of(tokens) or ("Apple" if ent["model"] and ent["model"].startswith("iPhone") else None)
    ent["unsupported_brand"] = bool(set(tokens) & V.NOT_SOLD_BRANDS)
    lang = "ar" if is_arabic(question) or (set(tokens) & FRANCO) else "en"
    return _special({"question": question, "tokens": tokens, "tags": tags, "intent": intent, "confidence": round(conf, 3),
                     "entities": ent, "lang": lang, "category": "mobiles", "category_confidence": round(cat_conf, 3)})


def _special(parsed):
    """Thanks, a product we do not sell, or words the assistant does not know: parsed["special"] tells the answer."""
    tokens, ent = parsed["tokens"], parsed["entities"]
    if set(tokens) & THANKS and len(tokens) <= 4:
        parsed["special"] = "thanks"
    elif unsupported_product(tokens) and parsed["category"] == "mobiles" and not ent.get("model"):
        parsed["special"] = "unsupported_product"
        ent["unsupported_product"] = unsupported_product(tokens)
    elif looks_like_nonsense(tokens, ent):
        parsed["special"] = "nonsense"
    return parsed
