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
        "used": {"en": ["used", "second hand", "pre owned"], "ar": ["مستعمل", "استعمال", "مستخدم", "كسر زيرو"], "fr": ["mosta3mal", "used"]},
        "refurbished": {"en": ["refurbished", "renewed", "refurb"], "ar": ["مجدد", "ريفيربيشد", "متجدد", "رفربش"], "fr": ["refurbished", "mogaded"]}}
STORE = {"amazon": {"en": ["amazon", "Amazon", "amazon.eg", "amazon egypt"], "ar": ["امازون", "أمازون", "امزون"], "fr": ["amazon"]},
         "noon": {"en": ["noon", "Noon", "noon.com"], "ar": ["نون"], "fr": ["noon", "non"]}}
THOUSAND = {"en": ["k", "thousand", "000"], "ar": ["الف", "ألف", "الاف", "k"], "fr": ["alf", "k"]}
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
             "ريفيربيشد": "refurbished", "متجدد": "refurbished", "رفربش": "refurbished", "mogaded": "refurbished"}
STORE_READ = {"amazon": "amazon", "امازون": "amazon", "امزون": "amazon", "eg": None, "egypt": None,
              "noon": "noon", "نون": "noon", "non": "noon", "com": None}
TB_WORDS = {"tb", "tera", "تيرا", "تيرابايت"}
THOUSAND_WORDS = {"k", "thousand", "الف", "الاف", "alf"}
MIN_WORDS = {"فوق", "اكتر", "اكثر", "above", "over", "more", "min", "minimum", "starting"}
BETWEEN_WORDS = {"between", "بين", "ma", "ben"}       # "between 30k and 40k": the first number is the minimum
