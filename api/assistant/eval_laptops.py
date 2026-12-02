"""Hand-written laptop questions (2 Dec 2026), the way people in Egypt ask them.

DEV was used while building the laptop data; TEST was written before training and never used to change the data.
Each item: (question, intent or tuple of accepted intents, wanted values). Keys: "category" (default "laptops"),
entity names, and dotted ones for the processor / graphics card ("cpu.tier", "cpu.num", "cpu.gen", "gpu.num", "gpu.kind").
"""


def get(entities, key):
    v = entities
    for part in key.split("."):
        v = v.get(part) if isinstance(v, dict) else None
    return v


def check(parsed, want_intent, want):
    want = dict(want)
    category = want.pop("category", "laptops")
    if parsed.get("category") != category:
        return False
    intents = want_intent if isinstance(want_intent, tuple) else (want_intent,)
    if parsed["intent"] not in intents:
        return False
    return all(get(parsed["entities"], k) == v for k, v in want.items())


DEV_LAPTOPS = [
    ("ارخص لابتوب لينوفو", "cheapest", {"brand": "Lenovo"}),
    ("ارخص لابتوب جيمنج", "cheapest", {"use": "gaming"}),
    ("cheapest gaming laptop", "cheapest", {"use": "gaming"}),
    ("لابتوب i7 rtx 4060 بكام", "price", {"cpu.tier": "i7", "gpu.num": "4060"}),
    ("how much is the lenovo legion", "price", {"family": "Legion", "brand": "Lenovo"}),
    ("ماك بوك اير m4 بكام", "price", {"family": "MacBook Air", "cpu.tier": "m4"}),
    ("macbook pro m4 pro price", "price", {"family": "MacBook Pro", "cpu.tier": "m4 pro"}),
    ("لابتوب تحت 20 الف", "browse", {"max_price": 20000}),
    ("عايز لابتوب للبرمجه في حدود 30 الف", "browse", {"use": "study", "max_price": 30000}),
    ("laptops under 25k", "browse", {"max_price": 25000}),
    ("hp victus امازون ولا نون", "compare", {"family": "Victus", "brand": "HP"}),
    ("قارن سعر لينوفو loq بين امازون ونون", "compare", {"family": "LOQ"}),
    ("is the asus tuf cheaper on amazon or noon", "compare", {"family": "TUF", "brand": "ASUS"}),
    ("سعر ديل لاتيتيود i5 رام 16", "price", {"family": "Latitude", "cpu.tier": "i5", "ram_gb": 16}),
    ("لابتوب رام 16 و 512 ssd", ("browse", "price", "cheapest"), {"ram_gb": 16, "storage_gb": 512}),
    ("احسن عروض اللابتوبات النهارده", "deals", {}),
    ("best laptop deals", "deals", {}),
    ("سعر لابتوب hp victus نزل ولا طلع", "history", {"family": "Victus"}),
    ("price history of macbook air", "history", {"family": "MacBook Air"}),
    ("ارخص لابتوب رايزن 7", "cheapest", {"cpu.tier": "ryzen 7"}),
    ("ارخص لابتوب كور الترا 7", "cheapest", {"cpu.tier": "ultra 7"}),
    ("cheapest laptop with rtx 4050", "cheapest", {"gpu.num": "4050"}),
    ("لابتوب ايسوس فيفو بوك بكام", "price", {"family": "Vivobook", "brand": "ASUS"}),
    ("arkhas laptop dell", "cheapest", {"brand": "Dell"}),
    ("laptop hp bkam", "price", {"brand": "HP"}),
    ("لابتوب مستعمل ارخص حاجه", "cheapest", {"condition": "used"}),
    ("ارخص لابتوب متجدد", "cheapest", {"condition": "refurbished"}),
    ("لابتوب جيمنج من 30 لحد 50 الف", "browse", {"use": "gaming", "min_price": 30000, "max_price": 50000}),
    ("thinkpad i7 جيل 11 بكام", "price", {"family": "ThinkPad", "cpu.tier": "i7", "cpu.gen": 11}),
    ("لابتوب rtx 3050 في نون", ("browse", "price", "cheapest"), {"gpu.num": "3050", "store": "noon"}),
    ("ارخص ايفون 15 برو", "cheapest", {"category": "mobiles", "model": "iPhone 15 Pro"}),
    ("سامسونج a56 بكام", "price", {"category": "mobiles", "model": "Galaxy A56"}),
    ("عندكم لابتوبات", ("browse", "other"), {}),
    ("لابتوب ابل", ("browse", "price", "cheapest"), {"brand": "Apple"}),
    ("msi cyborg rtx 4050 price", "price", {"family": "Cyborg", "gpu.num": "4050"}),
]

TEST_LAPTOPS = [
    ("عايز ارخص لابتوب اتش بي", "cheapest", {"brand": "HP"}),
    ("ايه ارخص لاب توب للالعاب", "cheapest", {"use": "gaming"}),
    ("what's the cheapest laptop for gaming", "cheapest", {"use": "gaming"}),
    ("لينوفو ليجن بكام", "price", {"family": "Legion", "brand": "Lenovo"}),
    ("سعر ماك بوك برو m4 كام", "price", {"family": "MacBook Pro", "cpu.tier": "m4"}),
    ("how much is a macbook air m2", "price", {"family": "MacBook Air", "cpu.tier": "m2"}),
    ("price of hp victus i5 rtx 3050", "price", {"family": "Victus", "cpu.tier": "i5", "gpu.num": "3050"}),
    ("لابتوب كور اي 7 جيل 13 و rtx 4060 بكام", "price", {"cpu.tier": "i7", "cpu.gen": 13, "gpu.num": "4060"}),
    ("لابتوب في حدود 25 الف للجامعه", "browse", {"max_price": 25000, "use": "study"}),
    ("معايا 40 الف عايز لابتوب جيمنج", ("browse", "cheapest"), {"max_price": 40000, "use": "gaming"}),
    ("i have 30k which laptop should i get", "browse", {"max_price": 30000}),
    ("dell vostro امازون ولا نون", "compare", {"family": "Vostro", "brand": "Dell"}),
    ("asus rog cheaper on noon or amazon", "compare", {"family": "ROG"}),
    ("اشتري لابتوب لينوفو ايديا باد منين", "compare", {"family": "IdeaPad"}),
    ("لابتوب رامات 32 بكام", ("price", "browse"), {"ram_gb": 32}),
    ("laptop 16gb ram 1tb ssd", ("browse", "price", "cheapest"), {"ram_gb": 16, "storage_gb": 1024}),
    ("عروض اللابتوبات", "deals", {}),
    ("any good laptop deals today", "deals", {}),
    ("سعر ماك بوك اير اتغير ازاي", "history", {"family": "MacBook Air"}),
    ("has the lenovo loq got cheaper", "history", {"family": "LOQ"}),
    ("ارخص لابتوب رايزن 5", "cheapest", {"cpu.tier": "ryzen 5"}),
    ("cheapest laptop with core ultra 5", "cheapest", {"cpu.tier": "ultra 5"}),
    ("ارخص لابتوب فيه rtx 4060", "cheapest", {"gpu.num": "4060"}),
    ("ديل انسبيرون بكام", "price", {"family": "Inspiron", "brand": "Dell"}),
    ("arkhas laptop lenovo gaming", "cheapest", {"brand": "Lenovo", "use": "gaming"}),
    ("laptop asus tuf bkam", "price", {"family": "TUF"}),
    ("ارخص لابتوب مستعمل", "cheapest", {"condition": "used"}),
    ("refurbished laptop cheapest", "cheapest", {"condition": "refurbished"}),
    ("لابتوبات من 20 لحد 35 الف", "browse", {"min_price": 20000, "max_price": 35000}),
    ("hp elitebook i5 جيل 10 سعره كام", "price", {"family": "EliteBook", "cpu.tier": "i5", "cpu.gen": 10}),
    ("لابتوب للتصميم تحت 60 الف", "browse", {"use": "design", "max_price": 60000}),
    ("ارخص لابتوب في امازون", "cheapest", {"store": "amazon"}),
    ("ارخص ريدمي نوت 14", "cheapest", {"category": "mobiles"}),
    ("ايفون 16 امازون ولا نون", "compare", {"category": "mobiles", "model": "iPhone 16"}),
    ("بتبيعوا لابتوبات", ("browse", "other"), {}),
    ("acer nitro rtx 4050 بكام", "price", {"family": "Nitro", "gpu.num": "4050"}),
    ("microsoft surface price", "price", {"family": "Surface"}),
    ("لابتوب سامسونج", ("browse", "price", "cheapest"), {}),
]
