"""What we sell and how people write it (Arabic, English, Franco)."""
MODELS = ["iPhone 11", "iPhone 11 Pro", "iPhone 11 Pro Max", "iPhone 12", "iPhone 12 mini", "iPhone 12 Pro", "iPhone 12 Pro Max",
          "iPhone 13", "iPhone 13 mini", "iPhone 13 Pro", "iPhone 13 Pro Max", "iPhone 14", "iPhone 14 Plus", "iPhone 14 Pro",
          "iPhone 14 Pro Max", "iPhone 15", "iPhone 15 Plus", "iPhone 15 Pro", "iPhone 15 Pro Max", "iPhone 16", "iPhone 16 Plus",
          "iPhone 16 Pro", "iPhone 16 Pro Max", "iPhone 16e", "iPhone 17", "iPhone 17 Pro", "iPhone 17 Pro Max", "iPhone 17e",
          "iPhone 18 Pro", "iPhone 18 Pro Max", "iPhone Air", "iPhone Duo", "iPhone SE"]
STORAGES = [64, 128, 256, 512, 1024, 2048]

# surface forms used to GENERATE questions (the model learns from them; the normaliser below reads them back)
IPHONE = {"en": ["iphone", "iPhone", "i phone", "iphon", "ifone"], "ar": ["ايفون", "آيفون", "أيفون", "ايفن", "ايفوون"],
          "fr": ["iphone", "ayfon", "aifon", "ifon"]}
VARIANT = {"pro": {"en": ["pro", "Pro"], "ar": ["برو", "بروو"], "fr": ["pro", "bro"]},
           "max": {"en": ["max", "Max"], "ar": ["ماكس", "ماكسس"], "fr": ["max", "maks"]},
           "plus": {"en": ["plus", "+"], "ar": ["بلس", "بلاس"], "fr": ["plus", "blus"]},
           "mini": {"en": ["mini"], "ar": ["ميني"], "fr": ["mini"]},
           "air": {"en": ["air", "Air"], "ar": ["اير", "إير", "اير"], "fr": ["air", "eir"]},
           "duo": {"en": ["duo"], "ar": ["ديو", "دو"], "fr": ["duo"]},
           "se": {"en": ["se", "SE"], "ar": ["اس اي", "se"], "fr": ["se"]}}
GB = {"en": ["gb", "GB", "giga", " gb", "g"], "ar": ["جيجا", "جيجابايت", "جيجا بايت", "جيبي", "gb"], "fr": ["giga", "gb", "g"]}
TB = {"en": ["tb", "TB", "tera"], "ar": ["تيرا", "تيرابايت", "tb"], "fr": ["tera", "tb"]}
COND = {"new": {"en": ["new", "brand new", "sealed"], "ar": ["جديد", "جديده", "متبرشم", "زيرو", "زيرو متبرشم"], "fr": ["gedid", "gdid", "zero"]},
        "used": {"en": ["used", "second hand", "pre owned"], "ar": ["مستعمل", "استعمال", "مستخدم", "كسر زيرو", "مستعمله", "مستعملين", "مستعمله نضيفه"], "fr": ["mosta3mal", "used"]},
        "refurbished": {"en": ["refurbished", "renewed", "refurb"], "ar": ["مجدد", "ريفيربيشد", "متجدد", "رفربش", "متجدده", "مجدده", "متجددين"], "fr": ["refurbished", "mogaded"]}}
STORE = {"amazon": {"en": ["amazon", "Amazon", "amazon.eg", "amazon egypt"], "ar": ["امازون", "أمازون", "امزون"], "fr": ["amazon"]},
         "noon": {"en": ["noon", "Noon", "noon.com"], "ar": ["نون"], "fr": ["noon", "non"]}}
THOUSAND = {"en": ["k", "thousand", "000"], "ar": ["الف", "ألف", "الاف", "k", "آلاف"], "fr": ["alf", "k", "alaf", "elf"]}
POUND = {"en": ["egp", "pounds", "le", ""], "ar": ["جنيه", "ج", "جنية", ""], "fr": ["geneh", "egp", ""]}

# --- reading surface forms back (used by the normaliser in nlu.py; all already text.normalise()d)
VARIANT_READ = {"pro": "Pro", "برو": "Pro", "بروو": "Pro", "bro": "Pro", "max": "Max", "ماكس": "Max", "ماكسس": "Max", "maks": "Max",
                "plus": "Plus", "بلس": "Plus", "بلاس": "Plus", "blus": "Plus", "mini": "mini", "ميني": "mini",
                "air": "Air", "اير": "Air", "eir": "Air", "duo": "Duo", "ديو": "Duo", "دو": "Duo", "se": "SE", "e": "e"}
COND_READ = {"new": "new", "brand": "new", "sealed": "new", "جديد": "new", "جديده": "new", "متبرشم": "new", "زيرو": "new",
             "gedid": "new", "gdid": "new", "zero": "new",
             "used": "used", "second": "used", "pre": "used", "owned": "used", "مستعمل": "used", "استعمال": "used", "مستخدم": "used",
             "كسر": "used", "mosta3mal": "used",
             "refurbished": "refurbished", "renewed": "refurbished", "refurb": "refurbished", "مجدد": "refurbished",
             "ريفيربيشد": "refurbished", "متجدد": "refurbished", "رفربش": "refurbished", "mogaded": "refurbished",
             "مستعمله": "used", "مستعملين": "used", "متجدده": "refurbished", "مجدده": "refurbished", "متجددين": "refurbished"}
STORE_READ = {"amazon": "amazon", "امازون": "amazon", "امزون": "amazon", "eg": None, "egypt": None,
              "noon": "noon", "نون": "noon", "non": "noon", "com": None}
TB_WORDS = {"tb", "tera", "تيرا", "تيرابايت"}
THOUSAND_WORDS = {"k", "thousand", "الف", "الاف", "alf", "alaf", "elf", "thousands"}
MIN_WORDS = {"فوق", "اكتر", "اكثر", "above", "over", "more", "min", "minimum", "starting"}
BETWEEN_WORDS = {"between", "بين", "ma", "ben"}       # "between 30k and 40k": the first number is the minimum

# ---------------------------------------------------------------- other brands (v3.4.0)
# Phones used to GENERATE training questions (the live catalogue comes from Gold; these only teach the
# network what a phone name looks like). Names are written like transform/cleaning.py writes them.
ANDROID_MODELS = {
    "Samsung": ["Galaxy A06", "Galaxy A07", "Galaxy A16", "Galaxy A17", "Galaxy A26", "Galaxy A36", "Galaxy A56", "Galaxy S24",
                "Galaxy S24 FE", "Galaxy S25", "Galaxy S25 Plus", "Galaxy S25 Ultra", "Galaxy S25 FE", "Galaxy S25 Edge",
                "Galaxy Z Fold 7", "Galaxy Z Flip 7", "Galaxy Z Flip 7 FE", "Galaxy M36"],
    "Xiaomi": ["Redmi 15C", "Redmi 15", "Redmi A5", "Redmi Note 14", "Redmi Note 14 Pro", "Redmi Note 14 Pro+", "Redmi Note 15 Pro",
               "Poco X7 Pro", "Poco F7", "Poco M7 Pro", "Xiaomi 15T", "Xiaomi 15T Pro", "Xiaomi 15 Ultra"],
    "Oppo": ["Oppo A5 Pro", "Oppo A6 Pro", "Oppo A3x", "Oppo A60", "Oppo Reno 14", "Oppo Reno 14 F", "Oppo Reno 14 Pro", "Oppo Find X8 Pro"],
    "Huawei": ["Huawei nova 13i", "Huawei nova 13", "Huawei nova 14", "Huawei nova 14 Pro", "Huawei nova Y72", "Huawei Pura 80 Ultra",
               "Huawei Mate X6"],
    "Honor": ["Honor X9c", "Honor X7c", "Honor X8c", "Honor X6c", "Honor 400", "Honor 400 Pro", "Honor 400 Lite", "Honor Magic 7 Pro"],
    "Realme": ["Realme C75", "Realme C71", "Realme 14 Pro", "Realme 14 Pro+", "Realme 15 Pro", "Realme Note 60", "Realme GT 7 Pro"],
    "Vivo": ["Vivo Y29", "Vivo Y19s", "Vivo Y39", "Vivo V50", "Vivo V50 Lite", "Vivo V60", "Vivo X200 Pro"],
    "Infinix": ["Infinix Hot 60", "Infinix Hot 60i", "Infinix Hot 60 Pro+", "Infinix Note 50 Pro", "Infinix Smart 10",
                "Infinix Smart 10 Plus", "Infinix GT 30 Pro", "Infinix Zero 40"],
}
# brand words (already text.normalise()d) -> brand; line words imply the brand too
BRAND_WORDS = {
    "apple": "Apple", "ابل": "Apple", "iphone": "Apple", "ايفون": "Apple", "ايفونات": "Apple",
    "samsung": "Samsung", "سامسونج": "Samsung", "سامسونغ": "Samsung", "galaxy": "Samsung", "جالاكسي": "Samsung", "جالكسي": "Samsung",
    "جلاكسي": "Samsung", "xiaomi": "Xiaomi", "شاومي": "Xiaomi", "redmi": "Xiaomi", "ريدمي": "Xiaomi", "poco": "Xiaomi", "بوكو": "Xiaomi",
    "oppo": "Oppo", "اوبو": "Oppo", "reno": "Oppo", "رينو": "Oppo", "huawei": "Huawei", "هواوي": "Huawei", "nova": "Huawei",
    "نوفا": "Huawei", "pura": "Huawei", "honor": "Honor", "هونر": "Honor", "اونر": "Honor", "realme": "Realme", "ريلمي": "Realme",
    "vivo": "Vivo", "فيفو": "Vivo", "infinix": "Infinix", "انفينكس": "Infinix", "انفنكس": "Infinix",
}
# Arabic spellings of name words -> the English word (to read "ريدمي نوت 14 برو" as "redmi note 14 pro")
AR_TO_LAT = {
    "سامسونج": "samsung", "سامسونغ": "samsung", "جالاكسي": "galaxy", "جالكسي": "galaxy", "جلاكسي": "galaxy", "شاومي": "xiaomi",
    "ريدمي": "redmi", "نوت": "note", "بوكو": "poco", "اوبو": "oppo", "رينو": "reno", "فايند": "find", "هواوي": "huawei",
    "نوفا": "nova", "بورا": "pura", "ميت": "mate", "هونر": "honor", "اونر": "honor", "ماجيك": "magic", "ريلمي": "realme",
    "فيفو": "vivo", "انفينكس": "infinix", "انفنكس": "infinix", "هوت": "hot", "سمارت": "smart", "الترا": "ultra", "لايت": "lite",
    "فولد": "fold", "فليب": "flip", "برو": "pro", "بروو": "pro", "ماكس": "max", "بلس": "plus", "بلاس": "plus", "ايدج": "edge",
    "نيو": "neo", "زد": "z",
}
# how the generator writes those words in Arabic (the reverse of AR_TO_LAT, one spelling each)
LAT_TO_AR = {"samsung": "سامسونج", "galaxy": "جالاكسي", "xiaomi": "شاومي", "redmi": "ريدمي", "note": "نوت", "poco": "بوكو",
             "oppo": "اوبو", "reno": "رينو", "find": "فايند", "huawei": "هواوي", "nova": "نوفا", "pura": "بورا", "mate": "ميت",
             "honor": "هونر", "magic": "ماجيك", "realme": "ريلمي", "vivo": "فيفو", "infinix": "انفينكس", "hot": "هوت",
             "smart": "سمارت", "ultra": "الترا", "lite": "لايت", "fold": "فولد", "flip": "فليب", "pro": "برو", "plus": "بلس",
             "edge": "ايدج"}
# model letters said in Arabic ("سامسونج اس 26", "بوكو اف 8", "هونر اكس 9"): read only inside a model name, where "اي"/"في" can't mean "any"/"in"
LETTER_AR = {"اس": "s", "اف": "f", "اي": "a", "ايه": "a", "ام": "m", "اكس": "x", "سي": "c", "واي": "y", "زد": "z", "جي": "g",
             "تي": "t", "في": "v", "نارزو": "narzo", "زيرو": "zero", "بلاي": "play", "ماجك": "magic"}
# how the generator says a model letter in Arabic (one spelling each)
AR_LETTER = {"s": "اس", "f": "اف", "a": "اي", "m": "ام", "x": "اكس", "c": "سي", "y": "واي", "z": "زد", "g": "جي", "t": "تي", "v": "في"}
NOT_SOLD_BRANDS = {"pixel", "بيكسل", "nokia", "نوكيا", "motorola", "موتورولا", "tecno", "تكنو", "oneplus", "ون بلس", "google"}
