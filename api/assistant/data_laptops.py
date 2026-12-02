"""Labelled laptop questions (2 Dec 2026), the same way data.py builds the phone ones.

A laptop phrase is built from segments: plain words (tag O) or slots: MODEL (brand + family: "lenovo legion",
"ماك بوك اير"), CPU ("i7 13620h", "رايزن 7", "m4 pro"), GPU ("rtx 4060", "كارت شاشه 3050"), RAM ("16gb ram",
"رامات 16"), STORAGE ("512 ssd", "1 تيرا"), COND, STORE, PRICE. Every example is labelled domain "laptops", so the
domain network learns to tell a laptop question from a phone one.
The specs are drawn from the real catalog's patterns (Gold, 1-2 Dec 2026: 577 laptops), and from made-up ones in
the same patterns, so tomorrow's laptop ("Legion Core Ultra 9 375HX RTX 6080") is read the same way.
"""
from . import vocab as V
from . import laptops as L

USE_SURFACE = {
    "gaming": {"ar": ["للجيمنج", "جيمنج", "للالعاب", "العاب", "جيمينج", "للعب"], "en": ["for gaming", "gaming", "for games"],
               "fr": ["gaming", "lel gaming", "lel al3ab"]},
    "design": {"ar": ["للتصميم", "للمونتاج", "للجرافيك", "تصميم", "للرندر"], "en": ["for design", "for video editing", "for editing", "for 3d"],
               "fr": ["lel design", "lel montage"]},
    "study": {"ar": ["للدراسه", "للبرمجه", "للجامعه", "للشغل", "لطالب", "للمذاكره", "للاوفيس"],
              "en": ["for programming", "for students", "for university", "for work", "for coding", "for office"],
              "fr": ["lel programming", "lel game3a", "lel shoghl"]},
}
GENERIC = {"ar": ["لابتوب", "لابتوب", "لاب توب", "لاب", "لابتوبات"], "en": ["laptop", "laptop", "notebook", "laptops"],
           "fr": ["laptop", "lab top", "labtop"]}

INTEL_NUMS = ["1235u", "1255u", "1335u", "1334u", "1355u", "13420h", "13450hx", "13500h", "13620h", "13650hx", "13700h", "14450hx",
              "14650hx", "14700hx", "12450hx", "1135g7", "1165g7", "8250u", "8350u", "10310u", "10610u", "11850h", "14900hx"]
ULTRA_NUMS = ["125h", "125u", "155h", "155u", "255h", "255hx", "225h", "226v", "256v", "258v", "275hx", "285h", "355", "365"]
RYZEN_NUMS = ["7445hs", "7520u", "5600h", "8845hs", "7735hs", "7235hs", "5500u", "7730u", "8940hx", "9955hx", "260", "170"]
GPUS = ["3050", "4050", "4060", "4070", "5050", "5060", "5070", "5080", "2050", "4080", "5090", "3060"]
RAMS = [8, 8, 16, 16, 16, 32, 32, 4, 12, 24, 64]
STORAGES = [256, 512, 512, 512, 1024, 1024, 2048]


def pick(r, xs): return xs[r.randrange(len(xs))]


def family_surface(r, lang, fam):
    brand, en, ar = L.FAMILIES[fam]
    word = pick(r, ar) if lang == "ar" and ar and r.random() < 0.7 else pick(r, en)
    if fam.startswith("MacBook") and r.random() < 0.35:
        word += f" {pick(r, ['13', '14', '15', '16'])}"
    elif fam in ("Legion", "IdeaPad", "Vivobook", "Zenbook", "Aspire", "Yoga", "Victus", "Pavilion") and r.random() < 0.25:
        word += f" {pick(r, ['3', '5', '7', '15', '16', 'slim 3', 'slim 5', 'pro 5', 'pro'])}"
    if r.random() < 0.3:
        b_en, b_ar = L.BRANDS[brand]
        word = f"{pick(r, b_ar if lang == 'ar' else b_en)} {word}"
    return word


def brand_surface(r, lang, brand):
    b_en, b_ar = L.BRANDS[brand]
    return pick(r, b_ar) if lang == "ar" and r.random() < 0.75 else pick(r, b_en)


def cpu_surface(r, lang, kind=None):
    kind = kind or pick(r, ["intel", "intel", "intel", "ultra", "core", "ryzen", "ryzen", "apple", "other"])
    ar = lang == "ar"
    if kind == "intel":
        d = pick(r, "35577799" if r.random() < 0.5 else "5577")
        head = pick(r, (["كور اي ", "اي ", "i", "core i", "انتل كور اي "] if ar else ["i", "core i", "intel core i", "intel i", "Core i"]))
        s = f"{head}{d}".replace("اي  ", "اي ")
        x = r.random()
        if x < 0.35:
            num = pick(r, [n for n in INTEL_NUMS])
            s += pick(r, [f" {num}", f"-{num}", f" {num.upper()}"])
        elif x < 0.55:
            g = pick(r, ["10", "11", "12", "13", "14"])
            s += pick(r, [f" جيل {g}", f" الجيل ال{g}"] if ar else [f" {g}th gen", f" gen {g}", f" {g} gen"])
        return s
    if kind == "ultra":
        d = pick(r, "579")
        s = pick(r, ([f"كور الترا {d}", f"الترا {d}", f"ultra {d}", f"core ultra {d}"] if ar else [f"core ultra {d}", f"ultra {d}", f"intel core ultra {d}"]))
        if r.random() < 0.35:
            s += f" {pick(r, ULTRA_NUMS)}"
        return s
    if kind == "core":
        d = pick(r, "357")
        return pick(r, [f"core {d}", f"core {d} {pick(r, ['120u', '150u', '210h', '240h'])}"] + ([f"كور {d}"] if ar else []))
    if kind == "ryzen":
        d = pick(r, "35799")
        s = pick(r, ([f"رايزن {d}", f"ryzen {d}", f"ريزن {d}", f"امد رايزن {d}"] if ar else [f"ryzen {d}", f"amd ryzen {d}", f"r{d}", f"Ryzen {d}"]))
        if r.random() < 0.3:
            s += f" {pick(r, RYZEN_NUMS)}"
        return s
    if kind == "apple":
        m = pick(r, "12345")
        s = pick(r, ([f"m{m}", f"ام {m}", f"شريحه m{m}", f"معالج m{m}"] if ar else [f"m{m}", f"M{m}", f"apple m{m}", f"m{m} chip"]))
        if r.random() < 0.25:
            s += pick(r, [" pro", " max"] if not ar else [" برو", " pro", " ماكس"])
        return s
    return pick(r, (["سناب دراجون", "snapdragon x", "سيليرون", "celeron"] if ar else ["snapdragon x", "snapdragon", "celeron", "intel celeron"]))


def gpu_surface(r, lang):
    n = pick(r, GPUS)
    if lang == "ar":
        return pick(r, [f"rtx {n}", f"rtx{n}", f"ار تي اكس {n}", f"كارت شاشه rtx {n}", f"كارت {n}", f"كارت شاشه {n}", "كارت شاشه",
                        "كارت شاشه منفصل", f"rtx {n}", "rtx", "gtx 1650", f"نفيديا {n}"])
    return pick(r, [f"rtx {n}", f"RTX {n}", f"rtx{n}", f"nvidia rtx {n}", f"geforce rtx {n}", "gtx 1650", "rtx", "dedicated gpu",
                    "graphics card", f"{n} gpu", f"rtx {n} gpu"])


def ram_surface(r, lang):
    g = pick(r, RAMS)
    if lang == "ar":
        return pick(r, [f"{g} جيجا رام", f"رام {g}", f"رامات {g}", f"{g} رام", f"رامات {g} جيجا", f"{g}gb ram", f"رام {g} جيجا"])
    if lang == "fr":
        return pick(r, [f"{g} ram", f"ram {g}", f"{g}gb ram", f"ram {g} giga"])
    return pick(r, [f"{g}gb ram", f"{g} gb ram", f"ram {g}gb", f"{g}g ram", f"{g}gb of ram", f"{g} ram", f"{g}GB RAM"])


def storage_surface(r, lang):
    g = pick(r, STORAGES)
    size = f"{g // 1024}" if g >= 1024 else f"{g}"
    if lang == "ar":
        unit = "تيرا" if g >= 1024 else pick(r, ["جيجا", "gb", ""])
        return pick(r, [f"{size} {unit} ssd".replace("  ", " "), f"ssd {size} {unit}".strip(), f"هارد {size} {unit}".strip(),
                        f"{size} {unit}".strip(), f"مساحه {size} {unit}".strip()])
    unit = "tb" if g >= 1024 else pick(r, ["gb", "GB", ""])
    return pick(r, [f"{size}{unit} ssd", f"{size} {unit} ssd".replace("  ", " "), f"ssd {size}{unit}", f"{size}{unit} storage", f"{size}{unit}"])


def laptop_segments(r, lang, need_spec=False, allow_store=True, allow_budget=False):
    """'لابتوب لينوفو ليجن i7 rtx 4060 رام 16 512 ssd' with the right tag on every part."""
    segs = []
    fam = pick(r, list(L.FAMILIES)) if r.random() < 0.55 else None
    gaming = fam in L.GAMING_FAMILIES
    has_generic = r.random() < (0.45 if fam else 0.9)
    if has_generic:
        segs.append((pick(r, GENERIC[lang]), None))
    if fam:
        segs.append((family_surface(r, lang, fam), "MODEL"))
    elif r.random() < 0.4:
        segs.append((brand_surface(r, lang, pick(r, list(L.BRANDS))), None))
    if r.random() < 0.15 and not fam:
        u = pick(r, list(USE_SURFACE))
        segs.append((pick(r, USE_SURFACE[u][lang]), None))
    specs = []
    apple = fam and fam.startswith("MacBook")
    if r.random() < (0.5 if need_spec or not fam else 0.35):
        specs.append([(cpu_surface(r, lang, "apple" if apple else None), "CPU")])
    if not apple and r.random() < (0.5 if gaming else 0.22):
        specs.append([(gpu_surface(r, lang), "GPU")])
    if r.random() < 0.35:
        specs.append([(ram_surface(r, lang), "RAM")])
    if r.random() < 0.28:
        specs.append([(storage_surface(r, lang), "STORAGE")])
    if r.random() < 0.18:
        c = pick(r, ["new", "refurbished", "refurbished", "used"])
        specs.append([(pick(r, V.COND[c][lang]), "COND")])
    if len(specs) > 1 and r.random() < 0.3:
        r.shuffle(specs)
    for i, s in enumerate(specs):
        if i and r.random() < 0.15:
            segs.append(({"ar": "و", "en": "and", "fr": "w"}[lang] if lang != "en" or r.random() < 0.5 else "with", None))
        segs += s
    if not fam and not specs and not has_generic:
        segs.insert(0, (pick(r, GENERIC[lang]), None))
    if allow_store and r.random() < 0.2:
        st = pick(r, list(V.STORE))
        segs.append((pick(r, {"ar": ["في", "من"], "en": ["on", "at", "from"], "fr": ["fe", "men"]}[lang]), None))
        segs.append((pick(r, V.STORE[st][lang]), "STORE"))
    return segs


T = {
 "cheapest": {
  "ar": ["ارخص {P}", "ايه ارخص {P}", "عايز ارخص {P}", "فين ارخص {P}", "اقل سعر ل {P}", "ارخص {P} {B}", "ارخص لابتوب {U}",
         "ارخص لابتوب {U} {B}", "اوفر {P}", "دلني علي ارخص {P}", "ارخص {P} في {S}", "هات ارخص {P}", "مين ارخص {P}", "ارخص {C} {P}",
         "ارخص لابتوب في الموقع", "ارخص لاب {BR}", "ارخص لابتوب {BR}", "عاوز {P} بارخص سعر", "اقل سعر في {P}"],
  "en": ["cheapest {P}", "lowest price {P}", "cheapest {P} {B}", "cheapest laptop {U}", "find me the cheapest {P}", "what is the cheapest {P}",
         "best price for {P}", "cheapest {P} on {S}", "cheapest {BR} laptop", "lowest priced {P}", "cheapest {C} {P}", "most affordable {P}"],
  "fr": ["arkhas {P}", "3ayez arkhas {P}", "arkhas {P} {B}", "arkhas laptop {U}", "arkhas {BR} laptop"]},
 "compare": {
  "ar": ["{P} ارخص في امازون ولا نون", "قارن {P} بين امازون ونون", "اشتري {P} منين", "امازون ولا نون ل {P}", "{P} امازون ولا نون",
         "فرق السعر في {P} بين امازون ونون", "انهي ارخص في {P} امازون ولا نون", "قارنلي اسعار {P}", "{P} في نون ارخص ولا امازون",
         "اجيب {P} من امازون ولا من نون"],
  "en": ["compare {P} amazon vs noon", "is {P} cheaper on amazon or noon", "where should i buy {P}", "{P} amazon or noon",
         "amazon or noon for {P}", "which store is cheaper for {P}", "{P} noon vs amazon"],
  "fr": ["{P} amazon wala noon", "a4tery {P} mnen", "{P} noon wala amazon arkhas"]},
 "price": {
  "ar": ["بكام {P}", "سعر {P} كام", "{P} بكام", "كام سعر {P}", "سعر {P}", "{P} سعره كام", "عايز اعرف سعر {P}", "{P} بكام النهارده",
         "كام تمن {P}", "هو {P} بكام", "ممكن سعر {P}", "{P} تمنه كام"],
  "en": ["how much is {P}", "price of {P}", "{P} price", "what does {P} cost", "how much is the {P} now", "{P} how much", "price for {P}"],
  "fr": ["{P} bkam", "se3r {P} kam", "bkam el {P}"]},
 "history": {
  "ar": ["سعر {P} اتغير ازاي", "تاريخ سعر {P}", "{P} سعره نزل ولا طلع", "هل {P} رخص", "سعر {P} الاسبوع ده", "اشتري {P} دلوقتي ولا استني",
         "{P} سعره بيقل ولا بيزيد", "سعر {P} نزل"],
  "en": ["price history of {P}", "has {P} got cheaper", "{P} price trend", "did {P} drop in price", "should i wait for {P} to drop",
         "{P} price over time"],
  "fr": ["se3r {P} nezel wala tele3", "tarikh se3r {P}"]},
 "deals": {
  "ar": ["احسن عروض اللابتوبات", "ايه احسن عروض اللابتوبات النهارده", "اكبر توفير في اللابتوبات", "عروض لابتوبات {BR}", "فيه خصومات علي اللابتوبات",
         "احسن عرض علي {P}", "عروض اللاب توب", "ايه اكتر لابتوب عليه خصم", "اكبر فرق سعر في اللابتوبات", "عروض لابتوبات جيمنج"],
  "en": ["best laptop deals", "laptop deals today", "biggest savings on laptops", "best deals on {P}", "any good laptop offers",
         "{BR} laptop deals", "gaming laptop deals", "biggest laptop discounts"],
  "fr": ["a7sn 3orood laptop", "3orood el laptopat", "3orood laptop gaming"]},
 "browse": {
  "ar": ["عايز {P} {B}", "{P} {B}", "ميزانيتي {Pr} اجيب لابتوب ايه", "معايا {Pr} عايز لابتوب {U}", "ايه المتاح من {P}", "عندكم {P}",
         "ورني كل {P}", "لابتوبات {B}", "ايه احسن لابتوب {U} {B}", "عايز لابتوب {U}", "لابتوب {U} من {Pk} لحد {Pr}", "عندكم لابتوبات",
         "بتبيعوا لابتوبات", "لابتوبات {BR}", "لابتوبات {C}", "عايز لابتوب {BR} {B}", "ايه لابتوبات {BR} اللي عندكم", "لابتوب {U} في حدود {Pr}"],
  "en": ["laptops {B}", "{P} {B}", "i have {Pr} which laptop should i get", "show me {P}", "what {P} do you have", "best laptop {U} {B}",
         "laptop {U}", "do you sell laptops", "laptops between {Pk} and {Pr}", "{BR} laptops", "{C} laptops", "show me {BR} laptops {B}"],
  "fr": ["3ayez laptop {B}", "ma3aya {Pr} ageeb laptop eh", "laptop {U}", "laptopat {BR}"]},
}


def _render(r, lang, template, intent, price_surface, budget):
    segs = []
    pieces = (template.replace("{BR}", "\x00BR\x00").replace("{B}", "\x00B\x00").replace("{P}", "\x00P\x00").replace("{U}", "\x00U\x00")
              .replace("{Pr}", "\x00R\x00").replace("{Pk}", "\x00K\x00").replace("{C}", "\x00C\x00").replace("{S}", "\x00S\x00").split("\x00"))
    for p in pieces:
        if p == "P":
            segs += laptop_segments(r, lang, need_spec=intent in ("price", "compare", "history"), allow_store=intent in ("cheapest", "price", "browse"))
            if intent in ("cheapest", "browse") and r.random() < 0.3:
                b = pick(r, budget[lang]).split("{Pr}")
                segs += [(b[0].strip(), None), (price_surface(r, lang), "PRICE")]
        elif p == "K":
            segs.append((pick(r, ["10", "15", "20", "25", "30", "40", "50"]), "PRICE"))
        elif p == "BR":
            segs.append((brand_surface(r, lang, pick(r, list(L.BRANDS))), None))
        elif p == "U":
            segs.append((pick(r, USE_SURFACE[pick(r, list(USE_SURFACE))][lang]), None))
        elif p == "C":
            c = pick(r, ["used", "refurbished", "refurbished", "new"])
            segs.append((pick(r, V.COND[c][lang]), "COND"))
        elif p == "S":
            segs.append((pick(r, V.STORE[pick(r, list(V.STORE))][lang]), "STORE"))
        elif p == "R":
            segs.append((price_surface(r, lang), "PRICE"))
        elif p == "B":
            b = pick(r, budget[lang]).split("{Pr}")
            segs += [(b[0].strip(), None), (price_surface(r, lang), "PRICE")]
        elif p.strip():
            segs.append((p.strip(), None))
    return segs


def laptop_example(r, intent, lang, to_example, price_surface, budget):
    ex = to_example(r, _render(r, lang, pick(r, T[intent][lang]), intent, price_surface, budget), intent)
    ex["domain"] = "laptops"
    return ex
