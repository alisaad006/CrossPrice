"""Turn intent + entities into an answer, using ONLY the Gold serving tables (through GoldRepository).
Every number in an answer comes from the data; the model never invents a price."""
import re

BRANDS_SOLD = "Apple, Samsung, Xiaomi (Redmi, Poco), Oppo, Huawei, Honor, Realme, Vivo, Infinix"
STORE = {"amazon": {"ar": "أمازون", "en": "Amazon.eg"}, "noon": {"ar": "نون", "en": "Noon"}}
COND = {"new": {"ar": "جديد", "en": "new"}, "used": {"ar": "مستعمل", "en": "used"}, "refurbished": {"ar": "مجدد", "en": "refurbished"}}
NEEDS_MODEL = ("price", "compare", "history")


FSI, PDI = "\u2068", "\u2069"   # Unicode isolates: keep "iPhone 17 Pro Max 256GB" / "90,900" in order inside Arabic text


def iso(s, lang):
    return f"{FSI}{s}{PDI}" if lang == "ar" else s


def egp(v, lang):
    s = f"{int(round(v)):,}"
    return f"{iso(s, lang)} جنيه" if lang == "ar" else f"EGP {s}"


def storage_label(gb):
    return None if not gb else (f"{gb // 1024}TB" if gb >= 1024 else f"{gb}GB")


def phone_name(o, lang, with_cond=True):
    name = " ".join(p for p in (o["model"], o.get("storage") or storage_label(o.get("storage_gb"))) if p)
    cond = COND.get(o["condition"], {}).get(lang, o["condition"]) if with_cond and o.get("condition") else ""
    return (iso(name, lang) + (" " + cond if cond else "")).strip()


_BRAND_TOKENS = {"apple", "iphone", "samsung", "xiaomi", "oppo", "huawei", "honor", "realme", "vivo", "infinix"}


def model_key(name):
    """Words of a model name, comparable however it was written:
    'Galaxy S25+' / 'galaxy s25 plus' -> ['galaxy', 's', '25', 'plus']; 'Oppo Reno 14 F' -> ['reno', '14', 'f']."""
    text = re.sub(r"\+", " plus ", str(name).lower())
    text = re.sub(r"(?<=[a-z])(?=\d)|(?<=\d)(?=[a-z])", " ", text)
    return [w for w in re.findall(r"[a-z]+|\d+", text) if w not in _BRAND_TOKENS]


def resolve_model(e, offers):
    """Point the asked model at the names really in today's prices: the same name (exact), or the family of
    names that start with it ("Redmi Note 14" -> Note 14, Note 14 Pro, Note 14 Pro+). Nothing found: unchanged."""
    if not e.get("model"):
        return
    want = model_key(e["model"])
    # brand-aware (4 Dec 2026): model_key drops brand words, so "iPhone 16" and "Realme 16" both read ['16'];
    # only names of the asked brand are candidates, and the choice is sorted (never a random set order)
    brand = (e.get("brand") or "").lower()
    names = sorted({o["model"] for o in offers if o.get("model") and (not brand or (o.get("brand") or "").lower() == brand)})
    if e["model"] in names:
        e["exact_model"] = True
        return
    same = [m for m in names if model_key(m) == want]
    if same:
        e["model"], e["exact_model"] = same[0], True
        return
    family = sorted(m for m in names if model_key(m)[:len(want)] == want)
    if family:
        words = family[0].split()
        while words and not all(m.split()[:len(words)] == words for m in family):
            words.pop()
        if words:
            e["model"], e["exact_model"] = " ".join(words), False


def match(o, e, use_store=True, use_storage=True, use_cond=True):
    if e.get("brand") and o.get("brand") and o["brand"] != e["brand"]: return False
    if e.get("model"):
        if e.get("exact_model"):
            if o["model"] != e["model"]: return False
        elif not o["model"].startswith(e["model"]): return False
    if use_storage and e.get("storage_gb") and o.get("storage_gb") != e["storage_gb"]: return False
    if use_cond and e.get("condition") and o.get("condition") != e["condition"]: return False
    if use_store and e.get("store") and o.get("source") != e["store"]: return False
    if e.get("max_price") and o["price"] > e["max_price"]: return False
    if e.get("min_price") and o["price"] < e["min_price"]: return False
    return True


def card(o):
    return {k: o.get(k) for k in ("product_key", "model", "storage", "storage_gb", "condition", "source", "store_name", "price", "url", "image_url", "dt")}


def filtered(offers, e):
    """Offers that match; if nothing matches, relax storage, then condition, then store — and say what was relaxed."""
    steps = [dict(), dict(use_storage=False), dict(use_storage=False, use_cond=False), dict(use_storage=False, use_cond=False, use_store=False)]
    for i, kw in enumerate(steps):
        found = [o for o in offers if o.get("price") and match(o, e, **kw)]
        if found:
            relaxed = [k for k, flag in (("storage", "use_storage"), ("condition", "use_cond"), ("store", "use_store"))
                       if kw.get(flag) is False and e.get({"storage": "storage_gb", "condition": "condition", "store": "store"}[k])]
            return found, relaxed
    return [], []


def say(lang, ar, en):
    return ar if lang == "ar" else en


def relaxed_note(relaxed, lang):
    if not relaxed: return ""
    names = {"storage": ("المساحة", "storage"), "condition": ("الحالة", "condition"), "store": ("المتجر", "store")}
    items = [names[r][0 if lang == "ar" else 1] for r in relaxed]
    return say(lang, f" (مالقيتش نفس {' و'.join(items)} بالظبط، فده أقرب حاجة)", f" (no exact match for the {' and '.join(items)}, so this is the closest)")


def answer(parsed, repo, context=None):
    """`repo`: the GoldRepository of the question's category (parsed["category"]: the API passes the laptops one
    for a laptop question)."""
    special = special_answer(parsed)
    if special:
        return special
    if parsed.get("category") == "laptops":
        from .answer_laptops import answer_laptops
        return answer_laptops(parsed, repo, context)
    lang, intent, e = parsed["lang"], parsed["intent"], dict(parsed["entities"])
    q = parsed["question"]
    # follow-up questions ("and its price history?") reuse the phone from the previous answer
    if context and not e.get("model") and intent in NEEDS_MODEL + ("cheapest",):
        for k in ("model", "exact_model", "brand", "storage_gb", "condition"):
            if context.get(k) is not None and e.get(k) in (None, False): e[k] = context[k]
    # a bare phone name ("iPhone 15 Pro 256GB") is a price question
    if parsed["confidence"] < 0.6 and e.get("model") and intent not in NEEDS_MODEL:
        intent = "price"
    out = {"intent": intent, "confidence": parsed["confidence"], "entities": e, "lang": lang, "offers": [], "rows": [], "history": [],
           "category": "mobiles"}

    if e.get("unknown_model") and not e.get("model"):
        out["answer"] = say(lang, f"مالقيتش «{iso(e['unknown_model'], lang)}» في أسعار النهارده. اتأكد من اسم الموديل، أو اسأل عن الماركة كلها (مثلًا: أرخص آيفون).",
                            f"I couldn't find “{e['unknown_model']}” in today's prices. Check the model name, or ask about the whole brand (e.g. cheapest iPhone).")
        return out
    if e.get("unsupported_brand") and not e.get("model"):
        out.update(intent="other", answer=say(lang, f"الماركة دي مش عندنا لسه. بنقارن أمازون ونون لـ {iso(BRANDS_SOLD, lang)}.",
                                                f"We don't cover that brand yet. CrossPrice compares Amazon.eg and Noon for {BRANDS_SOLD}."))
        return out
    if intent == "other":
        out["answer"] = say(lang, "أهلًا! أنا مساعد CrossPrice، بقارن أسعار الموبايلات واللابتوبات. اسألني مثلًا: «أرخص آيفون 15 برو»، «سامسونج A56 بكام؟»، «أرخص لابتوب جيمنج RTX 4060» أو «ماك بوك اير M4 أمازون ولا نون؟»",
                            "Hi! I'm the CrossPrice assistant: I compare phone and laptop prices. Try: “cheapest iPhone 15 Pro”, “how much is the Galaxy A56?”, “cheapest gaming laptop with an RTX 4060” or “MacBook Air M4 Amazon or Noon?”.")
        out["suggestions"] = suggestions(lang)
        return out
    if intent in NEEDS_MODEL and not e.get("model"):
        out["answer"] = say(lang, "أي موبايل تقصد؟ اكتب الموديل، مثلًا: آيفون 16 برو 256 أو جالاكسي A56.", "Which phone do you mean? Add the model, e.g. iPhone 16 Pro 256GB or Galaxy A56.")
        return out

    if intent == "compare":
        e["store"] = None              # a comparison is Amazon.eg vs Noon: never filter one store out (Test AI-03)
    offers = repo.offers()
    resolve_model(e, offers)
    if intent == "deals":
        return _deals(out, repo, e, lang)
    found, relaxed = filtered(offers, e)
    if not found:
        out["answer"] = say(lang, "مالقيتش موبايل بالمواصفات دي في أسعار النهارده.", "I couldn't find a phone like that in today's prices.")
        if e.get("max_price"):
            out["answer"] += say(lang, " جرّب ميزانية أعلى شوية.", " Try a slightly higher budget.")
        return out
    found.sort(key=lambda o: o["price"])
    note = relaxed_note(relaxed, lang)

    if intent == "cheapest":
        # no condition asked → people usually mean a new phone; mention a cheaper refurbished/used one separately
        new = [o for o in found if o.get("condition") == "new"]
        alt = None
        if not e.get("condition") and new:
            alt = found[0] if found[0].get("condition") != "new" else None
            found = new
        best = found[0]
        other = next((o for o in offers if o["product_key"] == best["product_key"] and o["source"] != best["source"]), None)
        txt = say(lang, f"أرخص {phone_name(best, lang)}: {egp(best['price'], lang)} في {STORE[best['source']]['ar']}",
                  f"Cheapest {phone_name(best, lang)}: {egp(best['price'], lang)} on {STORE[best['source']]['en']}")
        if other and other["price"] == best["price"]:
            txt += say(lang, f"، ونفس السعر في {STORE[other['source']]['ar']}.", f"; {STORE[other['source']]['en']} has the same price.")
        elif other:
            diff = other["price"] - best["price"]
            txt += say(lang, f"، وفي {STORE[other['source']]['ar']} بـ {egp(other['price'], lang)} — يعني توفّر {egp(diff, lang)}.",
                       f"; {STORE[other['source']]['en']} has it for {egp(other['price'], lang)} — you save {egp(diff, lang)}.")
        else:
            txt += say(lang, " (موجود في متجر واحد بس النهارده).", " (only one store has it today).")
        if alt:
            txt += say(lang, f" ولو مش لازم جديد: {phone_name(alt, lang)} بـ {egp(alt['price'], lang)} في {STORE[alt['source']]['ar']}.",
                       f" If it doesn't have to be new: {phone_name(alt, lang)} for {egp(alt['price'], lang)} on {STORE[alt['source']]['en']}.")
        out.update(answer=txt + note, offers=[card(o) for o in ([best] + ([alt] if alt else []) + found[1:3])], context=_ctx(best))
        return out

    if intent in ("price", "compare"):
        groups = {}
        for o in found:
            groups.setdefault(o["product_key"], []).append(o)
        ranked = sorted(groups.values(), key=lambda g: (g[0]["condition"] != "new", g[0].get("storage_gb") or 0))
        lines = []
        for g in ranked[:4]:
            by = {o["source"]: o for o in sorted(g, key=lambda o: -o["price"])}
            parts = [f"{STORE[s][lang]} {egp(o['price'], lang)}" for s, o in sorted(by.items(), key=lambda kv: kv[1]["price"])]
            lines.append(f"{phone_name(g[0], lang)}: " + " · ".join(parts))
        head = ranked[0]
        by = {o["source"]: o for o in head}
        if intent == "compare" and len(by) == 2:
            a, n = by["amazon"]["price"], by["noon"]["price"]
            win = "noon" if n < a else "amazon"
            txt = say(lang, f"{phone_name(head[0], lang)} أرخص في {STORE[win]['ar']} بفرق {egp(abs(a - n), lang)} "
                            f"({STORE['amazon']['ar']} {egp(a, lang)} · {STORE['noon']['ar']} {egp(n, lang)}).",
                      f"{phone_name(head[0], lang)} is cheaper on {STORE[win]['en']} by {egp(abs(a - n), lang)} "
                      f"(Amazon.eg {egp(a, lang)} · Noon {egp(n, lang)}).") if a != n else \
                say(lang, f"{phone_name(head[0], lang)} بنفس السعر في المتجرين: {egp(a, lang)}.", f"{phone_name(head[0], lang)} costs the same on both: {egp(a, lang)}.")
        elif intent == "compare":
            s = next(iter(by))
            txt = say(lang, f"{phone_name(head[0], lang)} موجود في {STORE[s]['ar']} بس النهارده بـ {egp(by[s]['price'], lang)}.",
                      f"{phone_name(head[0], lang)} is only on {STORE[s]['en']} today, at {egp(by[s]['price'], lang)}.")
        else:
            txt = say(lang, "الأسعار النهارده:\n", "Today's prices:\n") + "\n".join(lines)
        out.update(answer=txt + note, offers=[card(o) for o in sorted(head, key=lambda o: o["price"])], rows=lines, context=_ctx(head[0]))
        return out

    if intent == "history":
        target = next((o for o in found if o.get("condition") == "new"), found[0]) if not e.get("condition") else found[0]
        pts = repo.history(target["product_key"], 30)
        out.update(history=pts, offers=[card(target)], context=_ctx(target))
        txt = say(lang, f"{phone_name(target, lang)} آخر {len(pts)} يوم عندنا:", f"{phone_name(target, lang)} over the last {len(pts)} days we have:")
        for s in ("noon", "amazon"):
            vals = [(p["date"], p[s]) for p in pts if p.get(s)]
            if len(vals) >= 2:
                (d0, v0), (d1, v1) = vals[0], vals[-1]
                lo = min(v for _, v in vals)
                move = say(lang, "نزل" if v1 < v0 else ("طلع" if v1 > v0 else "ثابت"), "down" if v1 < v0 else ("up" if v1 > v0 else "flat"))
                txt += say(lang, f"\n{STORE[s]['ar']}: {move} من {egp(v0, lang)} ({d0}) لـ {egp(v1, lang)} ({d1}) · أقل سعر {egp(lo, lang)}",
                           f"\n{STORE[s]['en']}: {move} from {egp(v0, lang)} ({d0}) to {egp(v1, lang)} ({d1}) · lowest {egp(lo, lang)}")
            elif vals:
                txt += say(lang, f"\n{STORE[s]['ar']}: يوم واحد بس ({egp(vals[0][1], lang)})", f"\n{STORE[s]['en']}: one day only ({egp(vals[0][1], lang)})")
        out["answer"] = txt + note
        return out

    # browse: cheapest offer per phone, cheapest phones first
    best = {}
    for o in found:
        if o["product_key"] not in best: best[o["product_key"]] = o
    items = list(best.values())[:8]
    cond = e.get("max_price") and say(lang, f" تحت {egp(e['max_price'], lang)}", f" under {egp(e['max_price'], lang)}") or ""
    txt = say(lang, f"لقيت {len(best)} موبايل{cond}. أرخصهم:", f"I found {len(best)} phone{'' if len(best) == 1 else 's'}{cond}. Cheapest first:")
    if set(parsed.get("tokens") or ()) & {"افضل", "احسن", "best", "a7sn", "afdal"}:
        txt = say(lang, "بنرتّب بالسعر، مش بالجودة. ", "Sorted by price, not by quality. ") + txt
    for o in items[:5]:
        txt += f"\n• {phone_name(o, lang)} — {egp(o['price'], lang)} ({STORE[o['source']][lang]})"
    out.update(answer=txt + note, offers=[card(o) for o in items])
    return out


def _deals(out, repo, e, lang):
    rows = repo.comparison(200)
    rows = [r for r in rows if match({**r, "source": None, "price": min(r["amazon_price"], r["noon_price"])}, e, use_store=False)]
    if not rows:
        out["answer"] = say(lang, "مفيش موبايلات في المتجرين بالمواصفات دي النهارده.", "No phone like that is on both stores today.")
        return out
    top = rows[:5]
    txt = say(lang, "أكبر توفير النهارده:", "Biggest savings today:")
    for r in top:
        win = r["cheapest_platform"]
        txt += say(lang, f"\n• {phone_name(r, lang)} — وفّر {egp(r['saving'], lang)} ({r['saving_pct']}%) في {STORE[win]['ar']}",
                   f"\n• {phone_name(r, lang)} — save {egp(r['saving'], lang)} ({r['saving_pct']}%) on {STORE[win]['en']}")
    out.update(answer=txt, rows=top)
    return out


def _ctx(o):
    return {"model": o["model"], "exact_model": True, "brand": o.get("brand"), "storage_gb": o.get("storage_gb"),
            "condition": o.get("condition"), "category": "mobiles"}


PRODUCT_NAMES = {"tablet": ("التابلت", "tablets"), "headphones": ("السماعات", "headphones"), "watch": ("الساعات", "watches"),
                 "tv": ("الشاشات والتلفزيونات", "TVs and monitors"), "accessory": ("الإكسسوارات", "accessories"),
                 "console": ("أجهزة الألعاب", "game consoles"), "camera": ("الكاميرات", "cameras")}


def special_answer(parsed):
    """Thanks / a product we do not cover / words the assistant was not trained on (nlu._special)."""
    kind, lang = parsed.get("special"), parsed["lang"]
    if not kind:
        return None
    out = {"intent": "other", "confidence": parsed["confidence"], "entities": parsed["entities"], "lang": lang, "offers": [],
           "rows": [], "history": [], "category": parsed.get("category", "mobiles")}
    if kind == "thanks":
        out["answer"] = say(lang, "العفو! لو عايز تقارن سعر موبايل أو لابتوب تاني، اسألني.", "You're welcome! Ask me about any other phone or laptop.")
    elif kind == "unsupported_product":
        ar, en = PRODUCT_NAMES.get(parsed["entities"].get("unsupported_product"), ("المنتج ده", "that product"))
        out["answer"] = say(lang, f"لسه مش بنقارن أسعار {ar}. CrossPrice بيقارن الموبايلات واللابتوبات بين أمازون ونون.",
                            f"We don't compare {en} yet. CrossPrice compares phones and laptops on Amazon.eg and Noon.")
        out["suggestions"] = suggestions(lang)
    else:
        out["answer"] = say(lang, "مافهمتش السؤال. اسألني عن موبايل أو لابتوب، مثلًا: «أرخص آيفون 16» أو «لابتوب جيمنج تحت 40 ألف».",
                            "I didn't understand that. Ask about a phone or a laptop, e.g. “cheapest iPhone 16” or “gaming laptop under 40k”.")
        out["suggestions"] = suggestions(lang)
    return out


def suggestions(lang):
    return (["أرخص آيفون 15 برو", "سامسونج A56 بكام؟", "أرخص لابتوب جيمنج", "ماك بوك اير M4 بكام؟", "معايا 15 ألف أجيب إيه؟"]
            if lang == "ar" else
            ["cheapest iPhone 15 Pro", "how much is the Galaxy A56?", "cheapest gaming laptop", "MacBook Air M4 price", "what can I get under 15k?"])
