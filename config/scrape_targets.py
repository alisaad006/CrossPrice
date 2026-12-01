"""
What the scrapers collect - edit this file to add categories or searches.
No code changes are needed in the scrapers themselves.

Each target produces its own Bronze file:
    bronze/<source>/<category>/dt=YYYY-MM-DD/products_<run>.json

Fields
------
category       : short lowercase name (letters, numbers, "_"), e.g. "mobiles", "laptops".
                 Use the SAME category name for Amazon and Noon so they can be matched later.
amazon         : search_terms  -> list of searches; each is typed into the Amazon search box.
                                  All results are merged into ONE Bronze file and
                                  de-duplicated by ASIN. (A single "search_term" also works.)
                                  An entry can be ("term", pages) to give that search its own page limit.
                 max_pages     -> page limit PER search term (None = follow all pages)
                 brands        -> keep only real phones of these brands (drops cases, chargers,
                                  tablets, watches, memory cards ...); see PHONE_BRANDS in
                                  scrapers/amazon_scraper.py. Leave out for other categories.
                 only_iphones  -> older switch: True = the strict iPhone filter.
noon           : urls          -> Noon listing pages (one per brand); all are read with ONE browser
                                  and uploaded as ONE Bronze file. An entry can be ("url", pages).
                 max_pages     -> default number of listing pages per url
daily          : False -> not part of the daily run (Airflow / the 07:00 Noon task); run it by hand:
                     python scripts/run_amazon_ingestion.py --category laptops
                     python scripts/run_noon_ingestion.py --category laptops
"""

BRANDS = ["Apple", "Samsung", "Oppo", "Huawei", "Xiaomi", "Realme", "Honor", "Vivo", "Infinix"]

# Why many searches: one "iPhone" search on Amazon.eg returns only ~15 real phones
# (the rest are cases and chargers). Searching per generation / series reaches far more
# listings. Every extra search is a few more requests, so keep the list focused.
AMAZON_TARGETS = [
    {
        "category": "mobiles",
        "brands": BRANDS,
        "search_terms": [
            # iPhone - measured 18-19 Nov: these 7 searches found 36 of the 37 unique phones
            "iPhone",
            "iPhone 18 Pro Max",
            "iPhone 18 Pro",
            "iPhone 17 Pro Max",
            "iPhone 17 Pro",
            "iPhone Air",
            "iPhone 16 Pro Max",
            # The other brands. A plain "Samsung Galaxy" search on Amazon.eg returns almost only cases and
            # screen protectors (probe 25 Nov: 0 phones in 160 results). Case titles never say "256GB RAM",
            # phone titles always do, so the searches carry the storage and RAM words.
            ("Samsung Galaxy Dual SIM 256GB RAM", 3),
            ("Samsung Galaxy A 128GB RAM", 2),
            ("Samsung Galaxy S Ultra 512GB", 1),
            ("Xiaomi Redmi 256GB RAM", 3),
            ("Redmi Note Pro 256GB RAM", 2),
            ("Xiaomi Poco 256GB RAM", 1),
            ("Oppo Dual SIM 256GB RAM", 2),
            ("Huawei nova 256GB RAM", 2),
            ("Honor Dual SIM 256GB RAM", 2),
            ("Realme 256GB RAM", 2),
            ("Vivo 256GB RAM", 2),
            ("Infinix 256GB RAM", 2),
            ("Infinix Smart 128GB RAM", 1),
        ],
        # page 3 almost never had a new iPhone
        "max_pages": 2,
    },
    {
        # Laptops (1 Dec 2026): collected into Bronze by hand for now (daily=False), so the daily phone run
        # stays as fast and as unlikely to meet Amazon's bot check as before. The scraper keeps laptops only
        # (memory + storage + a laptop word or CPU) and drops bags, chargers, RAM sticks and SSDs.
        "category": "laptops",
        "daily": False,
        "search_terms": [
            ("laptop 16GB RAM 512GB SSD", 3),
            ("laptop 8GB RAM 512GB SSD", 2),
            ("Lenovo IdeaPad laptop", 2),
            ("HP laptop Intel Core", 2),
            ("Dell laptop Intel Core", 2),
            ("ASUS Vivobook laptop", 2),
            ("Acer Aspire laptop", 2),
            ("gaming laptop RTX", 2),
            ("MacBook Air", 1),
            ("MacBook Pro", 1),
        ],
        "max_pages": 2,
    },
]

_NOON_MOBILES = "https://www.noon.com/egypt-en/electronics-and-mobiles/mobiles-and-accessories/mobiles-20905/"

NOON_TARGETS = [
    {
        "category": "mobiles",
        # the brand pages of Noon's "Mobiles" category (phones only, no accessories)
        "urls": [
            (_NOON_MOBILES + "apple/", 10),
            (_NOON_MOBILES + "samsung/", 15),
            (_NOON_MOBILES + "oppo/", 6),
            (_NOON_MOBILES + "huawei/", 6),
            (_NOON_MOBILES + "xiaomi/", 8),
            (_NOON_MOBILES + "realme/", 5),
            (_NOON_MOBILES + "honor/", 6),
            (_NOON_MOBILES + "vivo/", 5),
            (_NOON_MOBILES + "infinix/", 6),
        ],
        "max_pages": 6,
    },
    {
        # Noon's "Laptops" category (laptops only; checked 1 Dec 2026: 19 pages of 50). By hand for now.
        "category": "laptops",
        "daily": False,
        "urls": [
            ("https://www.noon.com/egypt-en/electronics-and-mobiles/computers-and-accessories/computers-new/laptops/", 20),
        ],
        "max_pages": 20,
    },
]


def pick(targets: list, category: str | None = None) -> list:
    """The targets to run: one category when asked for (--category laptops), otherwise the daily ones."""
    if category:
        return [t for t in targets if t["category"] == category]
    return [t for t in targets if t.get("daily", True)]
