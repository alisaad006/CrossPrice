"""Answers about laptops (2 Dec 2026), from the laptop Gold tables only (GoldRepository on gold_laptops).
Same rule as the phones: every number comes from the data, nothing is invented."""
from . import laptops as L
from .answer import COND, STORE, egp, iso, say, storage_label

NEEDS_SPEC = ("price", "compare", "history")
USE_NOTE = {"gaming": ("كلهم فيهم كارت شاشة منفصل أو من فئة الجيمنج", "all have a dedicated graphics card or are gaming models"),
            "design": ("كلهم فيهم كارت شاشة منفصل أو MacBook Pro", "all have a dedicated graphics card or are a MacBook Pro")}


def laptop_name(o, lang, with_cond=True):
    model = o["model"]
    brand = o.get("brand") or ""
    full = model if not brand or model.lower().startswith(brand.lower()) else f"{brand} {model}"
    name = " ".join(p for p in (full, o.get("storage") or storage_label(o.get("storage_gb"))) if p)
    cond = COND.get(o.get("condition"), {}).get(lang, o.get("condition")) if with_cond and o.get("condition") else ""
    return (iso(name, lang) + (" " + cond if cond else "")).strip()


def card(o):
    out = {k: o.get(k) for k in ("product_key", "model", "storage", "storage_gb", "condition", "source", "store_name", "price", "url",
                                 "image_url", "dt", "brand")}
    out["category"] = "laptops"
    return out


def _ctx(o):
    return {"model": o["model"], "exact_model": True, "brand": o.get("brand"), "storage_gb": o.get("storage_gb"),
            "condition": o.get("condition"), "category": "laptops"}


def _has_spec(e):
    return any(e.get(k) for k in ("model", "family", "brand", "cpu", "gpu", "ram_gb"))


def _relaxed_note(relaxed, lang):
    if not relaxed:
        return ""
    names = {"storage": ("المساحة", "storage"), "ram": ("الرامات", "memory"), "gpu": ("رقم كارت الشاشة", "graphics card number"),
             "cpu": ("رقم البروسيسور", "processor number"), "condition": ("الحالة", "condition"), "store": ("المتجر", "store")}
    items = [names[r][0 if lang == "ar" else 1] for r in relaxed]
    return say(lang, f" (مالقيتش نفس {' و'.join(items)} بالظبط، فده أقرب حاجة)",
               f" (no exact match for the {' and '.join(items)}, so this is the closest)")


def _exact(offers, e):
    """Follow-up on one laptop from the previous answer: that exact model (and storage / condition if known)."""
    out = [o for o in offers if o.get("model") == e["model"] and o.get("price")]
    for k in ("storage_gb", "condition"):
        if e.get(k):
            narrowed = [o for o in out if o.get(k) == e[k]]
            out = narrowed or out
    return out


def answer_laptops(parsed, repo, context=None):
    lang, intent, e = parsed["lang"], parsed["intent"], dict(parsed["entities"])
    if context and context.get("category") == "laptops" and not _has_spec(e) and intent in NEEDS_SPEC + ("cheapest",):
        for k in ("model", "exact_model", "brand", "storage_gb", "condition"):
            if context.get(k) is not None:
                e[k] = context[k]
    if intent == "other":
        intent = "browse"                  # "عندكم لابتوبات؟", "do you sell laptops": show them
    if parsed["confidence"] < 0.6 and _has_spec(e) and intent not in NEEDS_SPEC:
        intent = "price" if not e.get("max_price") else intent
    out = {"intent": intent, "confidence": parsed["confidence"], "entities": e, "lang": lang, "category": "laptops",
           "offers": [], "rows": [], "history": []}
    if e.get("unknown_spec"):
        out["note_unknown"] = e["unknown_spec"]
    if intent in NEEDS_SPEC and not _has_spec(e):
        out["answer"] = say(lang, "أي لابتوب تقصد؟ اكتب الماركة أو الموديل أو المواصفات، مثلًا: لينوفو LOQ i7 RTX 4060 أو ماك بوك اير M4.",
                            "Which laptop do you mean? Add the brand, model or specs, e.g. Lenovo LOQ i7 RTX 4060 or MacBook Air M4.")
        return out

    if intent == "compare":
        e["store"] = None
    offers = repo.offers()
    if intent == "deals":
        return _deals(out, repo, e, lang)
    if e.get("exact_model") and e.get("model"):
        found, relaxed = _exact(offers, e), []
    else:
        found, relaxed = L.filtered(offers, e)
    if not found:
        out["answer"] = say(lang, "مالقيتش لابتوب بالمواصفات دي في أسعار النهارده.", "I couldn't find a laptop like that in today's prices.")
        if e.get("max_price"):
            out["answer"] += say(lang, " جرّب ميزانية أعلى شوية.", " Try a slightly higher budget.")
        return out
    found.sort(key=lambda o: o["price"])
    note = _relaxed_note(relaxed, lang)
    if e.get("unknown_spec"):
        note += say(lang, f" (مفيش معالج اسمه «{iso(e['unknown_spec'], lang)}»، فده من غير شرط المعالج)",
                    f" (there is no “{e['unknown_spec']}” processor, so this ignores the processor)")
    use = USE_NOTE.get(e.get("use"))
    use_note = say(lang, f" ({use[0]})", f" ({use[1]})") if use else ""

    if intent == "cheapest":
        new = [o for o in found if o.get("condition") == "new"]
        alt = None
        if not e.get("condition") and new:
            alt = found[0] if found[0].get("condition") != "new" else None
            found = new
        best = found[0]
        other = next((o for o in offers if o["product_key"] == best["product_key"] and o["source"] != best["source"]), None)
        txt = say(lang, f"أرخص لابتوب: {laptop_name(best, lang)} بـ {egp(best['price'], lang)} في {STORE[best['source']]['ar']}",
                  f"Cheapest laptop: {laptop_name(best, lang)} for {egp(best['price'], lang)} on {STORE[best['source']]['en']}")
        if other and other["price"] == best["price"]:
            txt += say(lang, f"، ونفس السعر في {STORE[other['source']]['ar']}.", f"; {STORE[other['source']]['en']} has the same price.")
        elif other:
            txt += say(lang, f"، وفي {STORE[other['source']]['ar']} بـ {egp(other['price'], lang)} — يعني توفّر {egp(other['price'] - best['price'], lang)}.",
                       f"; {STORE[other['source']]['en']} has it for {egp(other['price'], lang)} — you save {egp(other['price'] - best['price'], lang)}.")
        else:
            txt += say(lang, " (موجود في متجر واحد بس النهارده).", " (only one store has it today).")
        if alt:
            txt += say(lang, f" ولو مش لازم جديد: {laptop_name(alt, lang)} بـ {egp(alt['price'], lang)} في {STORE[alt['source']]['ar']}.",
                       f" If it doesn't have to be new: {laptop_name(alt, lang)} for {egp(alt['price'], lang)} on {STORE[alt['source']]['en']}.")
        out.update(answer=txt + use_note + note, offers=[card(o) for o in ([best] + ([alt] if alt else []) + found[1:3])], context=_ctx(best))
        return out

    groups = {}
    for o in found:
        groups.setdefault(o["product_key"], []).append(o)

    if intent in ("price", "compare"):
        ranked = sorted(groups.values(), key=lambda g: (g[0].get("condition") != "new", min(o["price"] for o in g)))
        if intent == "compare":
            both = [g for g in ranked if len({o["source"] for o in g}) == 2]
            ranked = both + [g for g in ranked if g not in both]
        lines = []
        for g in ranked[:5]:
            by = {}
            for o in sorted(g, key=lambda o: -o["price"]):
                by[o["source"]] = o
            parts = [f"{STORE[s][lang]} {egp(o['price'], lang)}" for s, o in sorted(by.items(), key=lambda kv: kv[1]["price"])]
            lines.append(f"{laptop_name(g[0], lang)}: " + " · ".join(parts))
        head = ranked[0]
        by = {}
        for o in sorted(head, key=lambda o: -o["price"]):
            by[o["source"]] = o
        if intent == "compare" and len(by) == 2:
            a, n = by["amazon"]["price"], by["noon"]["price"]
            win = "noon" if n < a else "amazon"
            txt = (say(lang, f"{laptop_name(head[0], lang)} أرخص في {STORE[win]['ar']} بفرق {egp(abs(a - n), lang)} "
                             f"({STORE['amazon']['ar']} {egp(a, lang)} · {STORE['noon']['ar']} {egp(n, lang)}).",
                       f"{laptop_name(head[0], lang)} is cheaper on {STORE[win]['en']} by {egp(abs(a - n), lang)} "
                       f"(Amazon.eg {egp(a, lang)} · Noon {egp(n, lang)}).") if a != n else
                   say(lang, f"{laptop_name(head[0], lang)} بنفس السعر في المتجرين: {egp(a, lang)}.",
                       f"{laptop_name(head[0], lang)} costs the same on both: {egp(a, lang)}."))
        elif intent == "compare":
            s = next(iter(by))
            txt = say(lang, f"مفيش لابتوب بالمواصفات دي في المتجرين مع بعض النهارده. {laptop_name(head[0], lang)} موجود في {STORE[s]['ar']} بس بـ {egp(by[s]['price'], lang)}.",
                      f"No laptop like that is on both stores today. {laptop_name(head[0], lang)} is only on {STORE[s]['en']}, at {egp(by[s]['price'], lang)}.")
        else:
            more = len(groups) - len(lines)
            txt = say(lang, f"لقيت {len(groups)} لابتوب. أرخصهم النهارده:\n",
                      f"I found {len(groups)} laptop{'' if len(groups) == 1 else 's'}. Cheapest today:\n") + "\n".join(lines)
            if more > 0:
                txt += say(lang, f"\n… و{more} تانيين في صفحة اللابتوبات.", f"\n… and {more} more on the Laptops page.")
        out.update(answer=txt + use_note + note, offers=[card(o) for o in sorted(head, key=lambda o: o["price"])], rows=lines,
                   context=_ctx(head[0]))
        return out

    if intent == "history":
        target = next((o for o in found if o.get("condition") == "new"), found[0]) if not e.get("condition") else found[0]
        pts = repo.history(target["product_key"], 30)
        out.update(history=pts, offers=[card(target)], context=_ctx(target))
        txt = say(lang, f"{laptop_name(target, lang)} آخر {len(pts)} يوم عندنا:", f"{laptop_name(target, lang)} over the last {len(pts)} days we have:")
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
        if len(pts) < 2:
            txt += say(lang, "\n(اللابتوبات بدأنا نتابعها من 1 ديسمبر، فالتاريخ لسه قصير.)", "\n(Laptops are tracked since 1 Dec, so the history is still short.)")
        out["answer"] = txt + note
        return out

    # browse: cheapest offer per laptop, cheapest first
    best = {}
    for o in found:
        if o["product_key"] not in best:
            best[o["product_key"]] = o
    items = list(best.values())[:8]
    cond = ""
    if e.get("max_price") and e.get("min_price"):
        cond = say(lang, f" من {egp(e['min_price'], lang)} لـ {egp(e['max_price'], lang)}", f" from {egp(e['min_price'], lang)} to {egp(e['max_price'], lang)}")
    elif e.get("max_price"):
        cond = say(lang, f" تحت {egp(e['max_price'], lang)}", f" under {egp(e['max_price'], lang)}")
    txt = say(lang, f"لقيت {len(best)} لابتوب{cond}. أرخصهم:", f"I found {len(best)} laptop{'' if len(best) == 1 else 's'}{cond}. Cheapest first:")
    if set(parsed.get("tokens") or ()) & {"افضل", "احسن", "best", "a7sn", "afdal"}:
        txt = say(lang, "بنرتّب بالسعر، مش بالجودة. ", "Sorted by price, not by quality. ") + txt
    for o in items[:5]:
        txt += f"\n• {laptop_name(o, lang)} — {egp(o['price'], lang)} ({STORE[o['source']][lang]})"
    out.update(answer=txt + use_note + note, offers=[card(o) for o in items])
    return out


def _deals(out, repo, e, lang):
    rows = repo.comparison(500)
    keep = []
    for r in rows:
        fake = {**r, "source": None, "price": min(r["amazon_price"], r["noon_price"])}
        if L.matches(fake, e, use_store=False):
            keep.append(r)
    if not keep:
        out["answer"] = say(lang, "مفيش لابتوبات في المتجرين بالمواصفات دي النهارده.", "No laptop like that is on both stores today.")
        return out
    top = keep[:5]
    txt = say(lang, "أكبر توفير في اللابتوبات النهارده:", "Biggest laptop savings today:")
    for r in top:
        win = r["cheapest_platform"]
        txt += say(lang, f"\n• {laptop_name(r, lang)} — وفّر {egp(r['saving'], lang)} ({r['saving_pct']}%) في {STORE[win]['ar']}",
                   f"\n• {laptop_name(r, lang)} — save {egp(r['saving'], lang)} ({r['saving_pct']}%) on {STORE[win]['en']}")
    out.update(answer=txt, rows=top)
    return out
