"""Generate labelled training questions (intent + BIO slot tags) from templates.

Every question is built from segments: plain text (tag O) or a slot (MODEL, STORAGE, COND, STORE, PRICE).
Each segment is tokenised on its own, so the tags line up exactly with text.tokenize().
"""
import random
from .text import tokenize
from . import vocab as V

INTENTS = ["cheapest", "compare", "price", "history", "deals", "browse", "other"]
SLOTS = ["MODEL", "STORAGE", "COND", "STORE", "PRICE"]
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


def storage_surface(r, lang, gb):
    if gb >= 1024:
        n = gb // 1024
        return f"{n}{pick(r, ['', ' '])}{pick(r, V.TB[lang])}".strip()
    unit = pick(r, V.GB[lang])
    return f"{gb}{pick(r, ['', ' '])}{unit}".strip() if r.random() < 0.85 else str(gb)


def price_surface(r, lang):
    k = pick(r, [15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 75, 80, 90, 100, 110, 120, 150])
    style = r.random()
    if style < 0.45:
        s = f"{k} {pick(r, V.THOUSAND[lang])}"
    elif style < 0.75:
        s = f"{k * 1000}"
    else:
        s = f"{k},000"
    cur = pick(r, V.POUND[lang])
    return (s + (" " + cur if cur and r.random() < 0.4 else "")).strip()


BUDGET_WORDS = {"ar": ["تحت", "اقل من", "لحد", "في حدود", "بحد اقصي", "مايزيدش عن", "ب"], "en": ["under", "below", "less than", "up to", "max", "within", "for"],
                "fr": ["ta7t", "a2al men", "le7ad", "fe 7dood"]}
STORE_PREP = {"ar": ["في", "من", "علي"], "en": ["on", "at", "from", "in"], "fr": ["fe", "men", "3ala"]}


def product_segments(r, lang, need_model=True, allow_store=True, allow_budget=False):
    """iPhone phrase with optional storage / condition / store / budget, in a natural order."""
    segs = []
    model = pick(r, V.MODELS)
    has_model = need_model or r.random() < 0.7
    if has_model:
        segs.append((model_surface(r, lang, model), "MODEL"))
    else:
        segs.append((pick(r, {"ar": ["موبايل", "ايفون", "تليفون", "فون"], "en": ["iphone", "phone", "mobile"], "fr": ["mobile", "iphone"]}[lang]), None))
    extra = []
    if r.random() < 0.55:
        extra.append([(storage_surface(r, lang, pick(r, V.STORAGES)), "STORAGE")])
    if r.random() < 0.4:
        c = pick(r, list(V.COND))
        extra.append([(pick(r, V.COND[c][lang]), "COND")])
    r.shuffle(extra)
    for e in extra:
        segs += e
    if allow_store and r.random() < 0.3:
        st = pick(r, list(V.STORE))
        segs += [(pick(r, STORE_PREP[lang]), None), (pick(r, V.STORE[st][lang]), "STORE")]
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
BUDGET = {"ar": ["تحت {Pr}", "اقل من {Pr}", "في حدود {Pr}", "لحد {Pr}", "بحد اقصي {Pr}", "مايزيدش عن {Pr}"],
          "en": ["under {Pr}", "below {Pr}", "less than {Pr}", "up to {Pr}", "within {Pr}", "for {Pr}"],
          "fr": ["ta7t {Pr}", "a2al men {Pr}", "le7ad {Pr}"]}
POLITE = {"ar": ["لو سمحت", "من فضلك", "يا باشا", "بسرعه", ""], "en": ["please", "pls", ""], "fr": ["law sama7t", "please", ""]}


def _render(r, lang, template, intent):
    segs = []
    pieces = template.replace("{B}", "\x00B\x00").replace("{P}", "\x00P\x00").replace("{Pr}", "\x00R\x00").split("\x00")
    for p in pieces:
        if p == "P":
            segs += product_segments(r, lang, need_model=intent in ("compare", "price", "history") or r.random() < 0.8,
                                     allow_store=intent in ("cheapest", "price"), allow_budget=intent in ("cheapest", "browse"))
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


def generate(n=24000, seed=7):
    r = random.Random(seed)
    weights = {"cheapest": 1.3, "compare": 1.0, "price": 1.0, "history": 0.9, "deals": 0.7, "browse": 1.0, "other": 0.6}
    names = list(weights); cum = [weights[k] for k in names]
    out = []
    while len(out) < n:
        intent = r.choices(names, cum)[0]
        lang = r.choices(LANGS, [0.5, 0.35, 0.15])[0]
        tpls = T[intent][lang]
        ex = to_example(r, _render(r, lang, pick(r, tpls), intent), intent)
        if ex["tokens"]:
            out.append(ex)
    return out
