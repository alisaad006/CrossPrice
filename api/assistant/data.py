"""Generate labelled training questions (intent + BIO slot tags) from templates.

Every question is built from segments: plain text (tag O) or a slot (MODEL, STORAGE, COND, STORE, PRICE).
Each segment is tokenised on its own, so the tags line up exactly with text.tokenize().
"""
import random
from .catalog import CATALOG_MODELS
from .eval_v2 import HELD_OUT_MODELS
import re
from .text import tokenize
from . import vocab as V

INTENTS = ["cheapest", "compare", "price", "history", "deals", "browse", "other"]
SLOTS = ["MODEL", "STORAGE", "COND", "STORE", "PRICE", "CPU", "GPU", "RAM"]   # CPU/GPU/RAM: laptops (2 Dec 2026)
DOMAINS = ["mobiles", "laptops"]
TAGS = ["O"] + [f"{p}-{s}" for s in SLOTS for p in ("B", "I")]
LANGS = ["ar", "en", "fr"]


def pick(r, xs): return xs[r.randrange(len(xs))]


# ---------------------------------------------------------------- slot surfaces
def model_surface(r, lang, model):
    parts = model.replace("iPhone ", "").split()           # "17 Pro Max" / "16e" / "Air"
    out = []
    if r.random() < (0.85 if not parts[0][0].isdigit() else 0.7):
        out.append(pick(r, V.IPHONE[lang]))
    for p in parts:
        if p[0].isdigit():
            if p.endswith("e"):
                out.append(pick(r, [p, p[:-1] + " e", p[:-1] + "e"]))
            else:
                out.append(p)
        else:
            out.append(pick(r, V.VARIANT[p.lower()][lang]))
    s = " ".join(out)
    if lang == "en" and r.random() < 0.08:
        s = s.replace(" ", "")                               # "iPhone17ProMax"
    return s


ANDROID = sorted({(b, m) for b, ms in V.ANDROID_MODELS.items() for m in ms} |
                 {(b, m) for b, ms in CATALOG_MODELS.items() for m in ms if m not in HELD_OUT_MODELS})
_HELD = {m.lower() for m in HELD_OUT_MODELS}

# Each brand's naming pattern, so the model learns how a name is built rather than a fixed list: a phone listed
# tomorrow ("Galaxy A58", "Redmi Note 18 Pro") is read the same way. Held-out test phones are never produced.
def _n(r, lo, hi): return str(r.randint(lo, hi))
SYNTH = {
    "Samsung": [lambda r: f"Galaxy {pick(r, 'AAAMSF')}{r.randint(0, 99):02d}" + pick(r, ['', '', '', 's', ' FE', ' Plus', ' Ultra', ' Edge', ' 5G']),
                lambda r: f"Galaxy Z {pick(r, ['Fold', 'Flip'])} {_n(r, 5, 12)}" + pick(r, ['', '', ' FE', ' Ultra'])],
    "Xiaomi": [lambda r: f"Redmi {_n(r, 9, 20)}" + pick(r, ['', 'C', 'A', ' Pro', 'T']),
               lambda r: f"Redmi Note {_n(r, 9, 20)}" + pick(r, ['', ' Pro', ' Pro+', ' Pro Max', 'S', ' 5G']),
               lambda r: f"Redmi A{_n(r, 1, 9)}" + pick(r, ['', ' Pro', '+']),
               lambda r: f"Poco {pick(r, 'XFMC')}{_n(r, 3, 12)}" + pick(r, ['', ' Pro', ' Ultra', ' Pro Max', ' GT']),
               lambda r: f"Xiaomi {_n(r, 12, 19)}" + pick(r, ['', 'T', 'T Pro', ' Ultra', ' Pro', ' Lite'])],
    "Oppo": [lambda r: f"Oppo A{_n(r, 1, 99)}" + pick(r, ['', '', 'x', 's', 't', 'k', ' Pro', ' 5G']),
             lambda r: f"Oppo Reno {_n(r, 7, 18)}" + pick(r, ['', ' F', ' Pro', ' Pro+', 'T', ' Lite']),
             lambda r: f"Oppo Find X{_n(r, 5, 12)}" + pick(r, ['', ' Pro', ' Ultra', ' Neo']),
             lambda r: f"Oppo Find N{_n(r, 2, 6)}" + pick(r, ['', ' Flip'])],
    "Huawei": [lambda r: f"Huawei nova {_n(r, 9, 18)}" + pick(r, ['', 'i', 's', 'e', ' Pro', ' Max', 's Pro', ' Ultra', ' SE']),
               lambda r: f"Huawei nova Y{_n(r, 60, 99)}" + pick(r, ['', 's']),
               lambda r: f"Huawei Pura {_n(r, 60, 99)}" + pick(r, ['', ' Pro', ' Ultra', ' Pro+']),
               lambda r: f"Huawei Mate {pick(r, ['X', ''])}{_n(r, 5, 80)}" + pick(r, ['', ' Pro', ' Pro+', ' RS'])],
    "Honor": [lambda r: f"Honor X{_n(r, 5, 9)}{pick(r, 'abcdef')}" + pick(r, ['', '', ' Plus', ' Pro', ' Smart', ' 5G']),
              lambda r: f"Honor {r.choice([50, 70, 90, 200, 300, 400, 500, 600, 700])}" + pick(r, ['', ' Pro', ' Lite', ' Smart']),
              lambda r: f"Honor Magic {_n(r, 5, 10)}" + pick(r, ['', ' Pro', ' Lite', ' RSR']),
              lambda r: f"Honor Magic V{_n(r, 2, 8)}",
              lambda r: f"Honor Play {_n(r, 7, 60)}" + pick(r, ['', 'a', 'c', ' Plus'])],
    "Realme": [lambda r: f"Realme {_n(r, 10, 20)}" + pick(r, ['', ' Pro', ' Pro+', 'T', 't', ' 5G']),
               lambda r: f"Realme C{_n(r, 30, 120)}" + pick(r, ['', '', 's', 'x', 'i', 'y', ' Pro']),
               lambda r: f"Realme Note {_n(r, 50, 90)}" + pick(r, ['', 'x']),
               lambda r: f"Realme Narzo {_n(r, 50, 90)}" + pick(r, ['', 'a', 'i', ' Pro', 'i Prime']),
               lambda r: f"Realme GT {_n(r, 5, 9)}" + pick(r, ['', ' Pro', 'T'])],
    "Vivo": [lambda r: f"Vivo V{_n(r, 20, 90)}" + pick(r, ['', '', 'e', ' Lite', ' FE', ' Pro', ' 5G']),
             lambda r: f"Vivo Y{r.choice([_n(r, 1, 9).zfill(2), _n(r, 11, 99), _n(r, 100, 600)])}" + pick(r, ['', '', 's', 'd', 'e', 's Pro', ' Pro']),
             lambda r: f"Vivo X{r.choice([_n(r, 90, 99), _n(r, 100, 300)])}" + pick(r, ['', ' Pro', ' FE', ' Ultra'])],
    "Infinix": [lambda r: f"Infinix Hot {_n(r, 40, 80)}" + pick(r, ['', '', 'i', ' Pro', ' Pro+', 's']),
                lambda r: f"Infinix Note {_n(r, 30, 70)}" + pick(r, ['', 's', ' Pro', ' Pro+', ' VIP']),
                lambda r: f"Infinix Smart {_n(r, 7, 30)}" + pick(r, ['', ' Plus', ' HD', ' Pro']),
                lambda r: f"Infinix GT {_n(r, 10, 60)}" + pick(r, [' Pro', '']),
                lambda r: f"Infinix Zero {_n(r, 30, 60)}" + pick(r, ['', ' Ultra', ' Pro', ' Flip'])],
}


def synth_model(r):
    """A made-up but realistic name in one brand's pattern; never one of the held-out test phones."""
    while True:
        brand = pick(r, list(SYNTH))
        name = pick(r, SYNTH[brand])(r)
        if name.lower() not in _HELD:
            return brand, name


def android_pick(r):
    return synth_model(r) if r.random() < 0.45 else pick(r, ANDROID)
BRAND_SURFACE = {
    "Samsung": {"en": ["samsung", "Samsung", "galaxy"], "ar": ["سامسونج", "جالاكسي"], "fr": ["samsung"]},
    "Xiaomi": {"en": ["xiaomi", "redmi", "Xiaomi"], "ar": ["شاومي", "ريدمي"], "fr": ["xiaomi", "redmi"]},
    "Oppo": {"en": ["oppo", "OPPO"], "ar": ["اوبو"], "fr": ["oppo"]},
    "Huawei": {"en": ["huawei", "Huawei"], "ar": ["هواوي"], "fr": ["huawei"]},
    "Honor": {"en": ["honor", "Honor"], "ar": ["هونر", "اونر"], "fr": ["honor"]},
    "Realme": {"en": ["realme"], "ar": ["ريلمي"], "fr": ["realme"]},
    "Vivo": {"en": ["vivo"], "ar": ["فيفو"], "fr": ["vivo"]},
    "Infinix": {"en": ["infinix", "Infinix"], "ar": ["انفينكس"], "fr": ["infinix"]},
    "Apple": {"en": ["iphone", "apple"], "ar": ["ايفون", "ابل"], "fr": ["iphone"]},
}


LINE_WORDS = {"reno", "find", "nova", "pura", "mate", "hot", "smart", "magic"}   # these say the brand on their own


def android_surface(r, lang, brand, model):
    """'Galaxy S25 Ultra' -> 'samsung galaxy s25 ultra' / 'جالاكسي s25 الترا' / 's 25 ultra'; 'Redmi Note 14 Pro+' -> 'ريدمي نوت 14 برو بلس'."""
    words = model.replace("+", " plus").split()
    if words[0].lower() == brand.lower() and len(words) > 2 and words[1].lower() in LINE_WORDS and r.random() < 0.4:
        words = words[1:]                                     # "reno 14", "nova 13i" (the line says the brand)
    if brand == "Samsung":
        if r.random() < 0.35:
            words = words[1:]                                 # "a56", "s25 ultra"
        if r.random() < 0.3:
            words = [pick(r, ["samsung", "سامسونج" if lang == "ar" else "samsung"])] + words
    out = []
    for w in words:
        low = w.lower()
        if lang == "ar" and low in V.LAT_TO_AR and r.random() < 0.75:
            out.append(V.LAT_TO_AR[low])
        elif lang == "ar" and re.fullmatch(r"[a-z]\d+[a-z]?", low) and low[0] in V.AR_LETTER and r.random() < 0.3:
            m = re.fullmatch(r"([a-z])(\d+)([a-z]?)", low)     # "s26" -> "اس 26", "x9c" -> "اكس 9 سي"
            tail = (" " + V.AR_LETTER.get(m.group(3), m.group(3))) if m.group(3) else ""
            out.append(f"{V.AR_LETTER[m.group(1)]} {m.group(2)}{tail}")
        elif re.fullmatch(r"[a-z]\d+[a-z]?", low) and r.random() < 0.25:
            out.append(low[0] + " " + low[1:])                # "s 25"
        else:
            out.append(low if r.random() < 0.8 else w)
    return " ".join(out)


def storage_surface(r, lang, gb):
    if gb >= 1024:
        n = gb // 1024
        return f"{n}{pick(r, ['', ' '])}{pick(r, V.TB[lang])}".strip()
    unit = pick(r, V.GB[lang])
    return f"{gb}{pick(r, ['', ' '])}{unit}".strip() if r.random() < 0.85 else str(gb)


def price_surface(r, lang):
    k = pick(r, [3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 20, 22, 25, 28, 30, 35, 40, 45, 50, 55, 60, 70, 75, 80,
                 90, 100, 110, 120, 150])
    style = r.random()
    if style < 0.08:
        return f"{k * 1000 + pick(r, [500, 999, 250])}"        # "7500", "12999"
    if style < 0.16:
        return f"{k}k"                                         # "15k" (normalise splits it)
    if style < 0.45:
        s = f"{k} {pick(r, V.THOUSAND[lang])}"
    elif style < 0.75:
        s = f"{k * 1000}"
    else:
        s = f"{k},000"
    cur = pick(r, V.POUND[lang])
    return (s + (" " + cur if cur and r.random() < 0.4 else "")).strip()


BUDGET_WORDS = {"ar": ["تحت", "اقل من", "لحد", "في حدود", "بحد اقصي", "مايزيدش عن", "ب", "ميزانيتي", "معايا"],
                "en": ["under", "below", "less than", "up to", "max", "within", "for", "budget"],
                "fr": ["ta7t", "a2al men", "le7ad", "fe 7dood", "b", "ma3aya"]}
STORE_PREP = {"ar": ["في", "من", "علي"], "en": ["on", "at", "from", "in"], "fr": ["fe", "men", "3ala"]}


def product_segments(r, lang, need_model=True, allow_store=True, allow_budget=False):
    """iPhone phrase with optional storage / condition / store / budget, in a natural order."""
    segs = []
    android = r.random() < 0.55
    brand, model = android_pick(r) if android else ("Apple", pick(r, V.MODELS))
    cond_first = r.random() < (0.22 if lang == "en" else 0.08)
    if cond_first:
        c = pick(r, list(V.COND))
        segs.append((pick(r, V.COND[c][lang]), "COND"))
    has_model = need_model or r.random() < 0.7
    if has_model:
        if r.random() < 0.12:
            segs.append((pick(r, {"ar": ["ال", "الـ"], "en": ["the", "an", "a"], "fr": ["el"]}[lang]), None))
        segs.append((android_surface(r, lang, brand, model) if android else model_surface(r, lang, model), "MODEL"))
    else:
        generic = {"ar": ["موبايل", "ايفون", "تليفون", "فون"], "en": ["iphone", "phone", "mobile"], "fr": ["mobile", "iphone"]}[lang]
        if r.random() < 0.6:                                   # "موبايل سامسونج", "xiaomi phone", "اوبو"
            b = pick(r, list(BRAND_SURFACE))
            word = pick(r, BRAND_SURFACE[b][lang])
            text = pick(r, [word, f"{pick(r, generic[:1] + generic[2:])} {word}" if lang != "en" else f"{word} phone", word])
            segs.append((text, None))
        else:
            segs.append((pick(r, generic), None))
    extra = []
    if r.random() < 0.55:
        extra.append([(storage_surface(r, lang, pick(r, V.STORAGES)), "STORAGE")])
    if not cond_first and r.random() < 0.4:
        c = pick(r, list(V.COND))
        extra.append([(pick(r, V.COND[c][lang]), "COND")])
    r.shuffle(extra)
    for e in extra:
        segs += e
    if allow_store and r.random() < 0.3:
        st = pick(r, list(V.STORE))
        if r.random() < 0.75:                              # "on noon" / just "noon"
            segs.append((pick(r, STORE_PREP[lang]), None))
        segs.append((pick(r, V.STORE[st][lang]), "STORE"))
    if allow_budget and r.random() < 0.35:
        segs += [(pick(r, BUDGET_WORDS[lang]), None), (price_surface(r, lang), "PRICE")]
    return segs


# ---------------------------------------------------------------- templates ({P} = product phrase)
T = {
 "cheapest": {
  "ar": ["ارخص {P}", "ايه ارخص {P}", "عايز ارخص {P}", "فين ارخص {P}", "اقل سعر ل {P}", "ارخص سعر ل {P} فين", "مين ارخص {P}",
         "دورلي علي ارخص {P}", "هات ارخص {P}", "عاوز {P} بارخص سعر", "انهي ارخص {P}", "ابغي ارخص {P}", "اجيب {P} منين ارخص حاجه",
         "ارخص حاجه في {P}", "{P} ارخص واحد فين"],
  "en": ["cheapest {P}", "what is the cheapest {P}", "lowest price {P}", "lowest price for {P}", "find me the cheapest {P}",
         "where is the cheapest {P}", "best price for {P}", "i want the cheapest {P}", "cheapest {P} please", "show the lowest priced {P}",
         "which {P} is cheapest", "get me a cheap {P}"],
  "fr": ["arkhas {P}", "eh arkhas {P}", "3ayez arkhas {P}", "fein arkhas {P}", "a2al se3r {P}", "arkhas {P} fein"]},
 "compare": {
  "ar": ["{P} ارخص في امازون ولا نون", "قارن {P} بين امازون ونون", "اشتري {P} منين", "امازون ولا نون ل {P}", "فرق السعر في {P} بين امازون ونون",
         "{P} امازون ولا نون", "انهي ارخص في {P} امازون ولا نون", "قارنلي اسعار {P}", "مقارنه {P}", "{P} في نون ارخص ولا امازون"],
  "en": ["compare {P} amazon vs noon", "is {P} cheaper on amazon or noon", "where should i buy {P}", "amazon or noon for {P}",
         "price difference for {P}", "compare prices {P}", "{P} amazon vs noon", "which store is cheaper for {P}", "noon or amazon {P}"],
  "fr": ["{P} amazon wala noon", "a4tery {P} mnen", "qaren {P} amazon w noon", "{P} fe noon arkhas wala amazon"]},
 "price": {
  "ar": ["بكام {P}", "سعر {P} كام", "{P} بكام", "كام سعر {P}", "سعر {P}", "{P} سعره كام", "هو {P} بكام دلوقتي", "عايز اعرف سعر {P}",
         "ممكن سعر {P}", "{P} بكام النهارده"],
  "en": ["how much is {P}", "price of {P}", "{P} price", "what does {P} cost", "how much does {P} cost", "what is the price of {P}",
         "{P} cost", "tell me the price of {P}"],
  "fr": ["{P} bkam", "se3r {P} kam", "bkam {P}", "{P} se3ro kam"]},
 "history": {
  "ar": ["سعر {P} اتغير ازاي", "تاريخ سعر {P}", "{P} سعره نزل ولا طلع", "السعر عمل ايه في {P}", "هل {P} رخص", "{P} غلي ولا رخص",
         "سعر {P} الاسبوع ده", "اسعار {P} الشهر اللي فات", "{P} سعره بيتغير", "ورني سعر {P} علي مدار الايام", "انهي يوم كان {P} ارخص"],
  "en": ["price history of {P}", "has {P} got cheaper", "how did the price of {P} change", "{P} price trend", "is {P} going up or down",
         "{P} price over time", "show price history {P}", "did {P} drop in price", "when was {P} cheapest"],
  "fr": ["se3r {P} nezel wala tele3", "tarikh se3r {P}", "{P} ekhtalaf se3ro"]},
 "deals": {
  "ar": ["ايه احسن العروض النهارده", "فين اكبر توفير", "اكتر موبايل فيه فرق سعر", "احسن صفقه النهارده", "عروض النهارده", "ايه اكتر حاجه هوفر فيها",
         "اكبر فرق سعر بين امازون ونون", "فيه عروض حلوه", "ورني العروض", "احسن عروض علي {P}", "اكبر خصم"],
  "en": ["best deals today", "biggest savings", "where do i save the most", "top deals", "show me deals", "what are the best offers",
         "biggest price difference", "any good deals", "best deals on {P}", "deal of the day", "hot deals"],
  "fr": ["a7sn 3orood", "akbar tawfeer", "fe 3orood", "3orood el naharda"]},
 "browse": {
  "ar": ["ايه الموبايلات اللي {B}", "عايز موبايل {B}", "ميزانيتي {Pr} اجيب ايه", "اقدر اجيب ايه ب {Pr}", "ايه المتاح من {P}", "عندكم ايه من {P}",
         "ورني كل {P}", "ايه انواع {P} الموجوده", "ايفونات {B}", "معايا {Pr} اشتري ايه", "اجيب ايفون ايه {B}", "ايه الموجود {B}"],
  "en": ["what can i buy {B}", "phones {B}", "iphones {B}", "show me all {P}", "which {P} do you have", "i have {Pr} what should i get",
         "list {P} options", "what is available {B}", "options {B}", "what {P} models are there", "show iphones {B}"],
  "fr": ["eh el mawgood {B}", "ma3aya {Pr} ageeb eh", "3andoko eh men {P}", "mobilat {B}"]},
 "other": {
  "ar": ["ازيك", "عامل ايه", "السلام عليكم", "صباح الخير", "شكرا", "مين انت", "انت مين", "الجو عامل ايه", "احكيلي نكته", "ايه اخبار الكوره",
         "اكتبلي ايميل", "ازاي اطبخ رز", "مساء الخير", "اهلا", "تمام شكرا", "بتعمل ايه", "اسمك ايه", "ساعدني", "ممكن تساعدني", "هاي"],
  "en": ["hello", "hi", "thanks", "thank you", "who are you", "what's the weather", "tell me a joke", "how do i cook rice", "write an email",
         "good morning", "what can you do", "help", "how are you", "ok", "bye", "what is your name", "who won the match"],
  "fr": ["ezayak", "3amel eh", "shokran", "enta meen", "salam", "ahlan"]},
}
MORE = {
 "cheapest": {
  "ar": ["اقل سعر في {P}", "عاوز اقل سعر ل {P}", "{P} ارخص سعر كام", "ارخص مكان فيه {P}", "ابعتلي ارخص {P}", "لو عايز {P} رخيص الاقيه فين",
         "اوفر {P}", "اقل حاجه في {P}", "ارخص عرض علي {P}", "عايز {P} باقل سعر", "ممكن ارخص {P}", "دلني علي ارخص {P}"],
  "en": ["lowest priced {P}", "whats the lowest price on {P}", "cheapest place to buy {P}", "lowest price on {P}", "{P} lowest price",
         "best price on {P}", "where can i find {P} cheap", "need the cheapest {P}", "cheapest deal on {P}", "most affordable {P}"],
  "fr": ["arkhas {P} fe", "3ayez {P} rekhees", "a2al se3r le {P}", "arkhas makan {P}"]},
 "compare": {
  "ar": ["اجيب {P} من امازون ولا من نون", "فرق سعر {P} بين نون وامازون", "انهي محل ارخص ل {P}", "انهي متجر ارخص في {P}",
         "مين ارخص في {P} امازون ولا نون", "{P} نون ولا امازون", "{P} في امازون ارخص ولا في نون", "قارن بين امازون ونون في {P}",
         "الفرق في سعر {P} بين امازون ونون", "اشتري {P} من فين احسن", "انهي موقع ارخص ل {P}", "امازون ارخص ولا نون في {P}"],
  "en": ["noon vs amazon {P}", "amazon vs noon {P}", "{P} noon or amazon", "which is cheaper for {P} noon or amazon",
         "should i get {P} from amazon or noon", "which site is cheaper for {P}", "which store has the better price on {P}",
         "is {P} cheaper at noon than amazon", "{P} cheaper on noon or amazon", "compare {P} between stores", "difference in price for {P}"],
  "fr": ["{P} noon wala amazon", "a4tery {P} men amazon wala noon", "{P} amazon wala noon arkhas", "anhy arkhas fe {P}"]},
 "price": {
  "ar": ["كام تمن {P}", "{P} تمنه كام", "بكام ال {P}", "{P} بكام دلوقتي", "عايز اعرف {P} بكام", "سعر {P} النهارده", "{P} سعره كام في السوق",
         "هو {P} سعره كام", "قولي سعر {P}", "{P} بقي بكام"],
  "en": ["how much for {P}", "what is {P} going for", "{P} price in egypt", "price for {P}", "{P} price today", "what does {P} sell for",
         "what's {P} going for", "how much is {P} now", "current price of {P}", "{P} how much"],
  "fr": ["bkam el {P}", "{P} b kam", "se3r {P} el naharda", "{P} tamano kam"]},
 "history": {
  "ar": ["هو سعر {P} بيقل", "سعر {P} بيزيد ولا بيقل", "{P} سعره بيقل ولا بيزيد", "هل سعر {P} نزل", "سعر {P} نزل", "{P} رخص", "{P} غلي",
         "ورني تغير سعر {P}", "تاريخ اسعار {P}", "{P} سعره اتغير", "الايام اللي فاتت {P} سعره عمل ايه", "سعر {P} طلع"],
  "en": ["{P} price trend last week", "has {P} price dropped", "did {P} get cheaper", "price changes for {P}", "is {P} getting cheaper",
         "{P} price over the last days", "has the price of {P} gone up", "{P} price going down", "how much has {P} dropped"],
  "fr": ["se3r {P} nezel wala la", "{P} re5es", "{P} se3ro ben2al", "tarikh se3r {P}"]},
 "deals": {
  "ar": ["فين العروض", "ايه احسن ديل", "عايز اشوف الخصومات", "فيه تخفيضات", "ايه اكتر حاجه عليها خصم", "اكبر توفير بين المتجرين",
         "فين احسن عرض", "ايه اكبر فرق في الاسعار", "التخفيضات النهارده", "ايه الحاجات اللي نازله"],
  "en": ["best offers right now", "where's the biggest discount", "any deals today", "top deals right now", "show me the biggest savings",
         "best discount today", "what's on sale", "biggest price drops", "where do i save the most money"],
  "fr": ["fein el 3orood", "akbar tawfeer fein", "3orood eh el naharda", "fe takhfeedat"]},
 "browse": {
  "ar": ["ايفونات {B}", "ايه الايفونات اللي {B}", "عايز ايفون {B}", "ميزانيتي {Pr}", "معايا {Pr}", "معايا {Pr} ايه افضل ايفون",
         "ايه الموجود من {P}", "وريني كل موديلات {P}", "وريني موديلات {P}", "ايه المتاح من {P}", "ايفون {B} ايه المتاح",
         "ايفونات ما بين {Pr} و {Pr}", "ايفون {B}", "موبايل ايفون {B}", "ايفونات فوق {Pr}", "ايفونات اكتر من {Pr}"],
  "en": ["budget {Pr} which iphone", "my budget is {Pr}", "i have {Pr}", "what iphones can i get for {Pr}", "iphones between {Pr} and {Pr}", "iphone {B}",
         "show me iphones up to {Pr}", "iphones above {Pr}", "iphones over {Pr}", "what iphone fits {Pr}", "which {P} models do you have",
         "show me every {P}", "what can {Pr} buy me"],
  "fr": ["ma3aya {Pr}", "budget {Pr}", "iphonat ta7t {Pr}", "ageeb eh b {Pr}"]},
}
# v3.7: brands, budgets, ranges, conditions and the site itself (26 Nov 2026)
MORE2 = {
 "cheapest": {
  "ar": ["ارخص موبايل {BR}", "ارخص {BR}", "ارخص تليفون {BR} في {S}", "معايا {Pr} وعايز {BR} ايه ارخص حاجه", "ميزانيتي {Pr} عايز {BR} ارخص حاجه",
         "ارخص {BR} {B}", "ارخص موبايل في الموقع", "ايه ارخص حاجه عندكم", "بص انا ميزانيتي {Pr} وعايز {BR} ايه ارخص حاجه",
         "ممكن تقولي ارخص {P} فين", "لو سمحت عايز اعرف ارخص {P} موجود", "ارخص {C} {P}"],
  "en": ["cheapest {BR} phone", "cheapest {BR}", "what's the cheapest {BR}", "cheapest {BR} {B}", "cheapest {BR} on {S}", "cheapest phone on the site",
         "my budget is {Pr} what is the cheapest {BR}", "cheapest {C} {P}", "{P} {C} cheapest", "cheapest {BR} right now"],
  "fr": ["arkhas {BR}", "arkhas {BR} {B}", "arkhas mobile {BR}", "3ayez arkhas {BR}"]},
 "price": {
  "ar": ["السلام عليكم كنت عايز اعرف سعر {P} كام", "انا محتار بس الاول قولي بكام {P}", "{P} بكام وفين ارخص", "ممكن اعرف {P} بكام"],
  "en": ["how much is the {P}", "{P} how much", "what's the {P} going for"],
  "fr": ["{P} bkam", "el {P} bkam"]},
 "compare": {
  "ar": ["لو هشتري {P} اشتريه من امازون ولا نون احسن", "لو سمحت قارنلي سعر {P} بين امازون ونون", "{P} اشتريه منين امازون ولا نون",
         "{P} انهي متجر ارخص", "قارن سعر {P} بين امازون ونون"],
  "en": ["{P} which store is cheaper", "is the {P} cheaper on amazon or noon", "{P} amazon vs noon which is cheaper"],
  "fr": ["{P} amazon wala noon a7san", "{P} noon wala amazon arkhas"]},
 "history": {
  "ar": ["سعر {P} نزل ولا لسه", "{P} سعره بيطلع ولا بينزل", "{P} سعره اتغير الاسبوع ده", "هل سعر {P} هينزل ولا اشتري دلوقتي",
         "كنت عايز اشتري {P} هل سعره هينزل", "{P} سعره نزل ولا زي ما هو", "{P} السعر اتغير", "سعر {P} نزل الشهر ده"],
  "en": ["has the {P} price dropped", "did the {P} get cheaper", "has the {P} gone down in price", "{P} price trend", "should i wait for {P} to drop"],
  "fr": ["{P} el se3r nezel", "se3r {P} nezel wala la2"]},
 "deals": {
  "ar": ["فيه خصومات علي موبايلات {BR}", "عروض {BR}", "ايه اكتر موبايل نزل سعره", "ايه الموبايلات اللي سعرها نزل", "ايه اكبر خصم عندكم",
         "فيه عروض علي {BR}", "احسن عروض {BR} النهارده", "ايه اكتر حاجه نزلت النهارده"],
  "en": ["any good deals on {BR} phones", "biggest discounts on {BR}", "{BR} deals", "top price drops this week", "which phones dropped in price",
         "best {BR} offers today", "biggest price drops today"],
  "fr": ["feeh offers 3ala {BR}", "feeh takhfidat 3ala {BR}", "3orood {BR}", "eh akbar khasm"]},
 "browse": {
  "ar": ["موبايلات {B}", "عايز موبايل {BR} {B}", "موبايلات {BR} {B}", "ايه موبايلات {BR} اللي عندكم", "ايه موبايلات {BR} المتاحه",
         "موبايل {BR} ميزانيتي {Pr}", "موبايلات {C}", "موبايلات {C} في {S}", "موبايلات من {Pr} لحد {Pr}", "موبايلات {BR} من {Pr} لحد {Pr}",
         "موبايلات من {Pk} لحد {Pr}", "موبايلات {BR} من {Pk} لحد {Pr}", "{BR} من {Pk} ل {Pr}", "عايز {BR} من {Pk} لحد {Pr}",
         "عايز {BR} في حدود {Pr}", "{BR} تحت {Pr}", "ايه المتاح من {BR}", "تليفونات {BR}"],
  "en": ["phones {B}", "{BR} phones {B}", "show me {BR} phones", "{BR} phones", "{C} phones on {S}", "{C} phones {B}", "phones from {Pr} to {Pr}", "{BR} phones from {Pk} to {Pr}", "phones between {Pk} and {Pr}",
         "{BR} phones between {Pr} and {Pr}", "{BR} under {Pr}", "what {BR} phones do you have", "list {BR} phones"],
  "fr": ["3ayez mobile {B}", "3ayez mobile {BR} {B}", "mobilat {BR}", "mobilat {C}", "3ayez {BR} {B}", "mobilat {BR} men {Pk} le {Pr}"]},
}
for _intent, _langs in MORE2.items():
    for _lang, _tpls in _langs.items():
        T[_intent][_lang] = T[_intent][_lang] + _tpls

for _intent, _langs in MORE.items():
    for _lang, _tpls in _langs.items():
        T[_intent][_lang] = T[_intent][_lang] + _tpls

# chit-chat for "other": built from many topics, some with words that also appear in real questions (كام, النهارده)
OTHER_PARTS = {
 "ar": {"open": ["", "", "يا عم", "بقولك", "هو", "طب", "يا بوت", "لو سمحت"],
        "body": ["الماتش النهارده الساعه كام", "الساعه كام", "الجو عامل ايه النهارده", "الجو حر اوي", "مين كسب الماتش", "الاهلي ولا الزمالك",
                 "احكيلي نكته", "قولي حاجه تضحك", "انت بوت", "انت مين يا عم", "مين عملك", "اسمك ايه", "ايه اللي تقدر تعمله", "تعرف تعمل ايه",
                 "ساعدني في الواجب", "اكتبلي بوست", "ترجملي الجمله دي", "ازاي اعمل كيكه", "الدولار بكام", "الذهب بكام النهارده",
                 "صباح الفل", "مساء الفل", "صباح الخير", "مساء النور", "ايه الاخبار", "عامل ايه", "تمام", "اوك", "ههههه", "حلو", "طيب",
                 "تسلم", "تسلم يا معلم", "شكرا يا باشا", "متشكر", "باي", "سلام", "اهلا", "هاي", "ازيك", "انا زهقان", "عايز افسح فين",
                 "اقرب مطعم فين", "النت بطيء", "الكهربا قطعت", "فيلم حلو اتفرج عليه", "اغنيه حلوه", "عندي امتحان بكره",
                 "انتو بتوصلوا لحد البيت", "عندكم سماعات", "عندكم شواحن", "ازاي اشحن الموبايل بسرعه", "الموقع ده بتاع مين",
                 "بتجيبوا الاسعار منين", "انتو تبع امازون", "ممكن ادفع كاش", "فيه ضمان", "ايه رايك في الماتش امبارح", "شكرا جدا", "شكرا يا معلم",
                 "ازاي استخدم الموقع", "ممكن اكلم خدمه العملاء", "الموقع مش شغال", "عندكم ايربودز", "عندكم ساعات ذكيه"]},
 "en": {"open": ["", "", "hey", "so", "yo", "please"],
        "body": ["what time is it", "whats the weather", "what's up", "lol", "haha", "ok", "okay", "cool", "nice", "thx", "thanks", "ty",
                 "thank you so much", "bye", "see you", "good night", "who are you", "are you a bot", "who built you", "what can you do",
                 "tell me something funny", "tell me a joke", "can you help me with my homework", "write me a poem", "translate this to english",
                 "who won the game", "what's the dollar rate", "gold price today", "how do i make pasta", "recommend a movie",
                 "i'm bored", "how old are you", "where are you from", "what's your favorite color", "good morning", "hello there",
                 "what is crossprice", "how do you get the prices", "do you deliver", "do you have airpods",
                 "is this site legit", "how does this work", "can i pay cash", "is there a warranty", "who owns this site", "thanks a lot"]},
 "fr": {"open": ["", "ya basha", "bos"],
        "body": ["ezayak", "3amel eh", "shokran", "tamam", "enta meen", "el sa3a kam", "el gaw 3amel eh", "eh el akhbar", "hahaha", "salam",
                 "ahlan", "sa7 el nom", "mesa2 el kheir", "2ollii nokta"]},
}
BUDGET = {"ar": ["تحت {Pr}", "اقل من {Pr}", "في حدود {Pr}", "لحد {Pr}", "بحد اقصي {Pr}", "مايزيدش عن {Pr}", "تحت ال {Pr}", "في حدود ال {Pr}",
                 "ميزانيتي {Pr}", "ب {Pr}", "معايا {Pr}"],
          "en": ["under {Pr}", "below {Pr}", "less than {Pr}", "up to {Pr}", "within {Pr}", "for {Pr}", "budget {Pr}"],
          "fr": ["ta7t {Pr}", "a2al men {Pr}", "le7ad {Pr}", "b {Pr}", "fe 7dood {Pr}"]}
POLITE = {"ar": ["لو سمحت", "من فضلك", "يا باشا", "بسرعه", ""], "en": ["please", "pls", ""], "fr": ["law sama7t", "please", ""]}


def _render(r, lang, template, intent):
    segs = []
    pieces = (template.replace("{BR}", "\x00BR\x00").replace("{B}", "\x00B\x00").replace("{P}", "\x00P\x00")
              .replace("{Pr}", "\x00R\x00").replace("{Pk}", "\x00K\x00").replace("{C}", "\x00C\x00").replace("{S}", "\x00S\x00").split("\x00"))
    for p in pieces:
        if p == "P":
            segs += product_segments(r, lang, need_model=intent in ("compare", "price", "history") or r.random() < 0.8,
                                     allow_store=intent in ("cheapest", "price", "browse"), allow_budget=intent in ("cheapest", "browse"))
        elif p == "K":                                    # the first number of a range, often bare: "من 10 لحد 20 الف"
            segs.append((pick(r, ["5", "7", "8", "10", "12", "15", "20", "25", "30", "40"]), "PRICE"))
        elif p == "BR":
            b = pick(r, [k for k in BRAND_SURFACE if k != "Apple"] + ["Apple"])
            segs.append((pick(r, BRAND_SURFACE[b][lang]), None))
        elif p == "C":
            c = pick(r, ["used", "refurbished", "refurbished", "new"])
            segs.append((pick(r, V.COND[c][lang]), "COND"))
        elif p == "S":
            st = pick(r, list(V.STORE))
            segs.append((pick(r, V.STORE[st][lang]), "STORE")) 
        elif p == "R":
            segs.append((price_surface(r, lang), "PRICE"))
        elif p == "B":
            b = pick(r, BUDGET[lang]).split("{Pr}")
            segs += [(b[0].strip(), None), (price_surface(r, lang), "PRICE")]
        elif p.strip():
            segs.append((p.strip(), None))
    if r.random() < 0.15:
        pol = pick(r, POLITE[lang])
        if pol:
            segs = ([(pol, None)] + segs) if r.random() < 0.5 else (segs + [(pol, None)])
    return segs


def _typo(r, w):
    if len(w) < 4 or w.isdigit(): return w
    i = r.randrange(1, len(w) - 1)
    return w[:i] + w[i + 1:] if r.random() < 0.5 else w[:i] + w[i + 1] + w[i] + w[i + 2:]


def to_example(r, segs, intent, typo_rate=0.06):
    toks, tags = [], []
    for text, slot in segs:
        ts = tokenize(text)
        if slot is None:
            ts = [_typo(r, t) if r.random() < typo_rate else t for t in ts]
        for i, t in enumerate(ts):
            toks.append(t)
            tags.append("O" if slot is None else f"{'B' if i == 0 else 'I'}-{slot}")
    return {"tokens": toks, "tags": tags, "intent": intent}


LAPTOP_SHARE = 0.35       # of the questions (2 Dec 2026); the phones keep the same number as before at n=96,000


def generate(n=24000, seed=7):
    from .data_laptops import laptop_example
    r = random.Random(seed)
    weights = {"cheapest": 1.3, "compare": 1.0, "price": 1.0, "history": 0.9, "deals": 0.7, "browse": 1.0, "other": 0.9}
    names = list(weights); cum = [weights[k] for k in names]
    out = []
    while len(out) < n:
        intent = r.choices(names, cum)[0]
        lang = r.choices(LANGS, [0.5, 0.35, 0.15])[0]
        if intent != "other" and r.random() < LAPTOP_SHARE:
            out.append(laptop_example(r, intent, lang, to_example, price_surface, BUDGET))
            continue
        if intent == "other" and r.random() < 0.6:
            parts = OTHER_PARTS[lang]
            text = f"{pick(r, parts['open'])} {pick(r, parts['body'])}".strip()
            ex = to_example(r, [(text, None)], intent, typo_rate=0.04)
        else:
            tpls = T[intent][lang]
            ex = to_example(r, _render(r, lang, pick(r, tpls), intent), intent)
        if ex["tokens"]:
            ex["domain"] = "mobiles"      # "other" too: the domain only matters for real questions
            out.append(ex)
    return out
