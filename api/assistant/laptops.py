"""Laptops for the assistant (2 Dec 2026): how people write them, and how the Gold laptop names are read.

Gold laptop models are "family + processor + graphics + memory" (spark_jobs / transform/laptops.py), e.g.
    "LOQ Core i7-13650HX RTX 4060 16GB RAM", "MacBook Air 13 M4 16GB RAM", "Core i5-1334U 8GB RAM" (no family)
and the storage is separate ("512GB"). The trained networks find WHICH words are the family, the processor,
the graphics card, the memory, the storage, the budget ...; the readers below turn those words into values,
and offer_specs() reads the same values out of a Gold name, so a question and an offer can be compared.
"""
import re

# family -> (brand, English spellings, Arabic spellings). The first English spelling is how the family is written.
FAMILIES = {
    "IdeaPad": ("Lenovo", ["ideapad", "idea pad"], ["ايديا باد", "ايدياباد", "ايديباد"]),
    "ThinkPad": ("Lenovo", ["thinkpad", "think pad"], ["ثينك باد", "ثينكباد", "تينك باد"]),
    "ThinkBook": ("Lenovo", ["thinkbook", "think book"], ["ثينك بوك", "ثينكبوك"]),
    "Legion": ("Lenovo", ["legion"], ["ليجن", "ليجيون", "ليجون"]),
    "LOQ": ("Lenovo", ["loq"], ["لوك", "لوكيو"]),
    "Yoga": ("Lenovo", ["yoga"], ["يوجا", "يوغا"]),
    "Victus": ("HP", ["victus"], ["فيكتوس", "فكتوس"]),
    "Omen": ("HP", ["omen"], ["اومن", "اومين"]),
    "Pavilion": ("HP", ["pavilion"], ["بافيليون", "بافليون"]),
    "ProBook": ("HP", ["probook", "pro book"], ["بروبوك", "برو بوك"]),
    "EliteBook": ("HP", ["elitebook", "elite book"], ["اليت بوك", "ايليت بوك", "اليتبوك"]),
    "ZBook": ("HP", ["zbook", "z book"], ["زد بوك", "زي بوك"]),
    "OmniBook": ("HP", ["omnibook", "omni book"], ["اومني بوك", "اومنيبوك"]),
    "Envy": ("HP", ["envy"], ["انفي"]),
    "Spectre": ("HP", ["spectre"], ["سبكتر", "سبيكتر"]),
    "Inspiron": ("Dell", ["inspiron"], ["انسبيرون", "انسبايرون"]),
    "Vostro": ("Dell", ["vostro"], ["فوسترو", "فوسترو برو"]),
    "Latitude": ("Dell", ["latitude"], ["لاتيتيود", "لاتيتود"]),
    "Precision": ("Dell", ["precision"], ["بريسيجن", "بريسيشن"]),
    "XPS": ("Dell", ["xps"], ["اكس بي اس"]),
    "Alienware": ("Dell", ["alienware", "alien ware"], ["الين وير", "ايلين وير", "الينوير"]),
    "Vivobook": ("ASUS", ["vivobook", "vivo book"], ["فيفو بوك", "فيفوبوك"]),
    "Zenbook": ("ASUS", ["zenbook", "zen book"], ["زين بوك", "زنبوك", "زينبوك"]),
    "TUF": ("ASUS", ["tuf"], ["تاف", "توف"]),
    "ROG": ("ASUS", ["rog"], ["روج"]),
    "ExpertBook": ("ASUS", ["expertbook", "expert book"], ["اكسبيرت بوك"]),
    "Aspire": ("Acer", ["aspire"], ["اسباير", "اسبير"]),
    "Nitro": ("Acer", ["nitro"], ["نيترو", "نايترو"]),
    "Predator": ("Acer", ["predator"], ["بريداتور", "بريديتور"]),
    "Swift": ("Acer", ["swift"], ["سويفت"]),
    "MacBook Air": ("Apple", ["macbook air", "mac book air", "mba"], ["ماك بوك اير", "ماكبوك اير", "ماك اير"]),
    "MacBook Pro": ("Apple", ["macbook pro", "mac book pro", "mbp"], ["ماك بوك برو", "ماكبوك برو", "ماك برو"]),
    "MacBook Neo": ("Apple", ["macbook neo"], ["ماك بوك نيو"]),
    "MacBook": ("Apple", ["macbook", "mac book", "mac"], ["ماك بوك", "ماكبوك", "ماك"]),
    "Cyborg": ("MSI", ["cyborg"], ["سايبورج", "سايبورغ"]),
    "Modern": ("MSI", ["modern"], ["مودرن"]),
    "Katana": ("MSI", ["katana"], ["كاتانا"]),
    "Surface": ("Microsoft", ["surface"], ["سيرفس", "سيرفيس"]),
    "MagicBook": ("Honor", ["magicbook", "magic book"], ["ماجيك بوك"]),
    "MateBook": ("Huawei", ["matebook", "mate book"], ["ميت بوك", "ميتبوك"]),
    "LifeBook": ("Fujitsu", ["lifebook", "life book"], ["لايف بوك"]),
    "FreeBook": ("Chuwi", ["freebook", "free book"], ["فري بوك"]),
}
GAMING_FAMILIES = {"ROG", "TUF", "Legion", "LOQ", "Victus", "Omen", "Nitro", "Predator", "Alienware", "Cyborg", "Katana"}
BRANDS = {
    "Lenovo": (["lenovo"], ["لينوفو", "لنوفو", "لينوڤو"]),
    "HP": (["hp", "h p"], ["اتش بي", "اتش بى", "اتشبي", "hp"]),
    "Dell": (["dell"], ["ديل", "دل"]),
    "ASUS": (["asus"], ["اسوس", "ايسوس", "أسوس"]),
    "Acer": (["acer"], ["ايسر", "اسير", "أيسر"]),
    "Apple": (["apple"], ["ابل", "آبل"]),
    "MSI": (["msi"], ["ام اس اي", "msi"]),
    "Microsoft": (["microsoft"], ["مايكروسوفت", "ميكروسوفت"]),
    "Huawei": (["huawei"], ["هواوي"]),
    "Honor": (["honor"], ["هونر"]),
    "Gigabyte": (["gigabyte"], ["جيجابايت براند"]),
    "Fujitsu": (["fujitsu"], ["فوجيتسو"]),
    "Dynabook": (["dynabook", "toshiba"], ["توشيبا"]),
    "Chuwi": (["chuwi"], ["تشوي"]),
    "Samsung": (["samsung"], ["سامسونج"]),
}
BRANDS_SOLD = "Lenovo, HP, Dell, ASUS, Acer, Apple (MacBook), MSI, Microsoft, Honor, Gigabyte, Fujitsu, Chuwi"

# words that say "laptop" (already text.normalise()d / tokenised)
LAPTOP_WORDS = {"laptop", "laptops", "labtop", "lap", "notebook", "notebooks", "لابتوب", "لابتوبات", "لاب", "لابات", "لابتب",
                "نوت بوك", "ultrabook", "gaming", "جيمنج", "جيمينج", "جيمنق", "rtx", "gtx", "ryzen", "رايزن", "macbook", "ماكبوك",
                "ssd", "رامات", "رام", "ram", "processor", "معالج", "بروسيسور", "بروسيسر", "كارت", "gpu", "intel", "انتل",
                "snapdragon", "celeron", "سيليرون", "xeon"} | {w for _, (_, en, ar) in FAMILIES.items() for s in en + ar
                                                              for w in [s] if " " not in s and s not in ("mac", "modern", "swift", "ماك", "مودرن", "سويفت", "دل", "hp")}
# words that only a laptop question has, even inside a phone-like sentence ("لابتوب ايفون"? no: "macbook")
STRONG_LAPTOP = {"laptop", "laptops", "labtop", "notebook", "لابتوب", "لابتوبات", "لاب", "لابات", "لابتب", "macbook", "ماكبوك", "ultrabook"}

USE = {"gaming": ({"gaming", "game", "games", "gamer", "جيمنج", "جيمينج", "جيمنق", "العاب", "الالعاب", "للالعاب", "للجيمنج", "gamers",
                   "العاب", "لعب", "للعب", "قيمنق"}),
       "design": ({"design", "designer", "editing", "montage", "render", "rendering", "3d", "تصميم", "التصميم", "للتصميم", "جرافيك",
                   "مونتاج", "المونتاج", "للمونتاج", "رندر", "اوتوكاد", "autocad", "فوتوشوب", "photoshop"}),
       "study": ({"study", "student", "students", "university", "college", "school", "office", "work", "programming", "coding",
                  "developer", "دراسه", "للدراسه", "الدراسه", "جامعه", "للجامعه", "الجامعه", "طالب", "طلبه", "مذاكره", "شغل", "للشغل",
                  "برمجه", "للبرمجه", "البرمجه", "مبرمج", "اوفيس", "مكتب"})}


def _norm(s):
    return re.sub(r"\s+", " ", s.lower()).strip()


# reading words back: multi-word spellings are matched on the joined text
_FAMILY_READ = sorted(((_norm(s), fam) for fam, (_, en, ar) in FAMILIES.items() for s in en + ar), key=lambda x: -len(x[0]))
_BRAND_READ = sorted(((_norm(s), b) for b, (en, ar) in BRANDS.items() for s in en + ar), key=lambda x: -len(x[0]))


def family_of(text):
    """'ليجن 5 برو' -> 'Legion'; 'mac book air' -> 'MacBook Air'."""
    t = f" {_norm(text)} "
    for s, fam in _FAMILY_READ:
        if f" {s} " in t:
            return fam
    return None


def brand_of_text(text):
    t = f" {_norm(text)} "
    for s, b in _BRAND_READ:
        if f" {s} " in t:
            return b
    fam = family_of(text)
    return FAMILIES[fam][0] if fam else None


def use_of(tokens):
    for use, words in USE.items():
        if set(tokens) & words:
            return use
    return None


def is_laptop_question(tokens):
    """Rule: the question names a laptop, a laptop family or a laptop part."""
    toks = set(tokens)
    if toks & STRONG_LAPTOP:
        return True
    text = " ".join(tokens)
    if family_of(text) and not re.search(r"\b(phone|موبايل|تليفون|ايفون|iphone)\b", text):
        fam = family_of(text)
        # "vivo", "honor magic", "mate" are phones too: a family word alone is enough only for laptop-only families
        return fam not in ("Vivobook",) or "book" in text or "بوك" in text
    if re.search(r"\b(rtx|gtx|ryzen|رايزن|celeron|xeon|snapdragon|ssd)\b", text):
        return True
    if re.search(r"\b(i[3579]|كور|core)\b", text) and not re.search(r"(iphone|ايفون)", text):
        return True
    if re.search(r"\bultra [3579] \d{3}\b", text):
        return True
    if re.search(r"\b(رام|رامات|ram)\b", text) and re.search(r"\b(لاب|laptop|جيمنج|gaming)", text):
        return True
    return False


# ---------------------------------------------------------------- readers for the slot words
_AR_NUM = {"اي": "i", "آي": "i", "ار": "r", "ام": "m"}


def read_cpu(words):
    """-> {"tier": "i7" | "ultra 7" | "core 7" | "ryzen 7" | "m4" | "m4 pro" | "snapdragon" | "celeron" | "xeon" | "n",
            "num": "13620" | None, "gen": 13 | None}  or None."""
    w = [_AR_NUM.get(x, x) for x in words]
    t = " ".join(w)
    t = t.replace("كور", "core").replace("الترا", "ultra").replace("رايزن", "ryzen").replace("انتل", "intel").replace("جيل", "gen")
    t = re.sub(r"\b(i|r|m)\s+(\d)\b", r"\1\2", t)                  # "i 7" -> "i7", "ام 4" -> "m4"
    t = re.sub(r"\bryzen(\d)\b", r"ryzen \1", t)
    out = None
    num = None
    m = re.search(r"\b(\d{4,5})\s*[a-z]*\b", t) or re.search(r"\b(?:ultra|core|ryzen|ai)\s*\d\s+(\d{3})\b", t)
    if m:
        num = m.group(1)
    gen = None
    g = re.search(r"\b(?:gen|generation)\s*(\d{1,2})\b|\b(\d{1,2})\s*(?:th|st|nd|rd)?\s*gen\b", t)
    if g:
        gen = int(g.group(1) or g.group(2))
    for rx, fmt in ((r"\bultra\s*(\d)\b", "ultra {}"), (r"\bryzen\s*(?:ai\s*)?(\d)\b", "ryzen {}"), (r"\br([3579])\b", "ryzen {}"),
                    (r"\bi([3579])\b", "i{}"), (r"\bm([1-6])\b", "m{}"), (r"\bcore\s*([3579])\b", "core {}")):
        x = re.search(rx, t)
        if x:
            out = fmt.format(x.group(1))
            if fmt == "m{}":
                if re.search(r"\b(pro|برو)\b", t): out += " pro"
                elif re.search(r"\b(max|ماكس)\b", t): out += " max"
            break
    if out is None:
        for rx, tier in ((r"snapdragon|سناب", "snapdragon"), (r"celeron|سيليرون", "celeron"), (r"xeon|زيون", "xeon"),
                         (r"\bn\s*(100|150|200|4020|5000)\b", "n")):
            if re.search(rx, t):
                out = tier
                break
    if out is None and gen is None:
        return None
    if num and gen is None:
        gen = intel_gen(num)
    return {"tier": out, "num": num, "gen": gen}


def intel_gen(num):
    if not num: return None
    if len(num) == 5: return int(num[:2])
    if len(num) == 4: return int(num[:2]) if num[0] == "1" and num[1] in "0123456" else int(num[0])
    return None


def read_gpu(words):
    """-> {"kind": "RTX" | "GTX" | "any", "num": "4060" | None} or None."""
    t = " ".join(words).lower()
    t = t.replace("ار تي اكس", "rtx").replace("ارتي اكس", "rtx").replace("جي تي اكس", "gtx").replace("ار تكس", "rtx")
    m = re.search(r"\b(rtx|gtx)\s*(\d{3,4})\b", t) or re.search(r"\b(\d{4})\b", t)
    if m and m.lastindex == 2:
        return {"kind": m.group(1).upper(), "num": m.group(2)}
    if m:
        n = m.group(1)
        return {"kind": "GTX" if n.startswith("1") else "RTX", "num": n}
    if re.search(r"\brtx\b", t): return {"kind": "RTX", "num": None}
    if re.search(r"\bgtx\b", t): return {"kind": "GTX", "num": None}
    if re.search(r"(كارت|gpu|graphics|نفيديا|nvidia|dedicated|منفصل)", t): return {"kind": "any", "num": None}
    return None


def read_ram(words):
    for w in words:
        m = re.fullmatch(r"(\d{1,2})(?:gb|g|جيجا)?", w)
        if m and int(m.group(1)) in (4, 6, 8, 12, 16, 18, 24, 32, 36, 40, 48, 64):
            return int(m.group(1))
    return None


# ---------------------------------------------------------------- reading a Gold laptop name
def offer_specs(model):
    """'LOQ Core i7-13650HX RTX 4060 16GB RAM' -> family LOQ, cpu i7 (13650, gen 13), gpu RTX 4060, ram 16."""
    m = model or ""
    fam = next((f for f in sorted(FAMILIES, key=len, reverse=True) if m.startswith(f)), None)
    cpu = None
    for rx, fmt in ((r"Ryzen AI MAX\+? (\d{3})", "ryzen ai max"), (r"Core Ultra (\d)(?: (\d{3})[A-Z]*)?", "ultra {}"), (r"Core [iI](\d)(?:-(\d{4,5})[A-Z0-9]*)?", "i{}"),
                    (r"Ryzen (?:AI )?(?:MAX\+? )?(?:9 HX|(\d))(?: (\d{3,4})[A-Z]*)?", "ryzen {}"), (r"\bCore (\d)(?: (\d{3})[A-Z]*)?", "core {}"),
                    (r"\bM(\d)( Pro| Max)?\b", "m{}")):
        x = re.search(rx, m)
        if x:
            first = x.group(1) or "9"
            tier = fmt.format(first) if fmt != "ryzen ai max" else fmt
            if fmt == "ryzen ai max":
                cpu = {"tier": tier, "num": x.group(1), "gen": None}
                break
            if fmt == "m{}" and x.group(2): tier += x.group(2).lower()
            num = x.group(2) if fmt != "m{}" and x.lastindex and x.lastindex >= 2 else None
            cpu = {"tier": tier, "num": num, "gen": intel_gen(num) if fmt == "i{}" else None}
            break
    if cpu is None:
        for word, tier in (("Snapdragon", "snapdragon"), ("Celeron", "celeron"), ("Xeon", "xeon"), ("Intel N", "n")):
            if word in m:
                cpu = {"tier": tier, "num": None, "gen": None}
                break
    g = re.search(r"\b(RTX|GTX) (A?\d{3,4})\b", m)
    gpu = {"kind": g.group(1), "num": g.group(2)} if g else ({"kind": "Quadro", "num": None} if "Quadro" in m else None)
    r = re.search(r"\b(\d{1,2})GB RAM\b", m) or re.search(r"\b(\d{1,2})GB\b", m)
    return {"family": fam, "cpu": cpu, "gpu": gpu, "ram_gb": int(r.group(1)) if r else None}


def matches(o, e, use_store=True, use_storage=True, use_cond=True, use_ram=True, use_gpu_num=True, use_cpu_num=True):
    """Does a laptop offer fit what the question asked? (laptop entities: brand, family, cpu, gpu, ram_gb, use ...)"""
    s = o.get("_specs") or offer_specs(o.get("model"))
    if e.get("brand") and o.get("brand") and o["brand"].lower() != e["brand"].lower(): return False
    if e.get("family"):
        fam = e["family"]
        if fam == "MacBook":
            if not (s["family"] or "").startswith("MacBook"): return False
        elif s["family"] != fam: return False
    cq = e.get("cpu")
    if cq:
        co = s["cpu"] or {}
        if cq.get("tier") and co.get("tier") != cq["tier"]:
            if not (cq["tier"].startswith("m") and (co.get("tier") or "").startswith(cq["tier"])): return False
        if use_cpu_num and cq.get("num") and co.get("num") != cq["num"]: return False
        if use_cpu_num and cq.get("gen") and co.get("gen") is not None and co.get("gen") != cq["gen"]: return False
        if use_cpu_num and cq.get("gen") and co.get("gen") is None and not cq.get("tier"): return False
    gq = e.get("gpu")
    if gq:
        go = s["gpu"]
        if not go or go["kind"] == "Quadro" and gq["kind"] in ("RTX", "GTX"): return False
        if gq["kind"] in ("RTX", "GTX") and go["kind"] != gq["kind"]: return False
        if use_gpu_num and gq.get("num") and go.get("num") != gq["num"]: return False
    if e.get("use") == "gaming" and not ((s["gpu"] and s["gpu"]["kind"] in ("RTX", "GTX")) or s["family"] in GAMING_FAMILIES):
        return False
    if e.get("use") == "design" and not (s["gpu"] or (s["family"] or "").startswith("MacBook Pro")): return False
    if use_ram and e.get("ram_gb") and s["ram_gb"] != e["ram_gb"]: return False
    if use_storage and e.get("storage_gb") and o.get("storage_gb") != e["storage_gb"]: return False
    if use_cond and e.get("condition") and o.get("condition") != e["condition"]: return False
    if use_store and e.get("store") and o.get("source") != e["store"]: return False
    if e.get("max_price") and o["price"] > e["max_price"]: return False
    if e.get("min_price") and o["price"] < e["min_price"]: return False
    return True


RELAX = [("storage", "storage_gb", dict(use_storage=False)), ("ram", "ram_gb", dict(use_ram=False)),
         ("gpu", "gpu", dict(use_gpu_num=False)), ("cpu", "cpu", dict(use_cpu_num=False)),
         ("condition", "condition", dict(use_cond=False)), ("store", "store", dict(use_store=False))]


def filtered(offers, e):
    """Offers that match; if none, relax storage, memory, graphics number, processor number, condition, store in turn."""
    for o in offers:
        o.setdefault("_specs", offer_specs(o.get("model")))
    kw, relaxed = {}, []
    for step in [None] + RELAX:
        if step:
            name, key, flag = step
            kw.update(flag)
            if e.get(key): relaxed.append(name)
        found = [o for o in offers if o.get("price") and matches(o, e, **kw)]
        if found:
            return found, relaxed
    return [], []
