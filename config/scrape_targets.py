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
                 max_pages     -> page limit PER search term (None = follow all pages)
                 only_iphones  -> True keeps only real iPhones (drops cases, chargers, ...).
                                  Set False for any other category.
noon           : url           -> a Noon category/listing page
                 max_pages     -> how many listing pages to read
"""

# Why many searches: one "iPhone" search on Amazon.eg returns only ~15 real phones
# (the rest are cases and chargers). Searching per generation reaches far more
# listings. Every extra search is a few more requests, so keep the list focused.
AMAZON_TARGETS = [
    {
        "category": "mobiles",
        # Measured on 18-19 Nov: these 7 searches found 36 of the 37 unique phones;
        # the other 7 (iPhone 17, 16 Pro, 16, 16e, 15, 14, 13) only repeated them.
        "search_terms": [
            "iPhone",
            "iPhone 18 Pro Max",
            "iPhone 18 Pro",
            "iPhone 17 Pro Max",
            "iPhone 17 Pro",
            "iPhone Air",
            "iPhone 16 Pro Max",
        ],
        "only_iphones": True,
        # page 3 almost never had a new phone
        "max_pages": 2,
    },
    # Example for later:
    # {"category": "laptops", "search_term": "laptop", "only_iphones": False, "max_pages": 5},
]

NOON_TARGETS = [
    {
        "category": "mobiles",
        "url": "https://www.noon.com/egypt-en/electronics-and-mobiles/mobiles-and-accessories/mobiles-20905/apple/",
        "max_pages": 10,
    },
    # Example for later:
    # {"category": "laptops", "url": "https://www.noon.com/egypt-en/<laptops category url>/", "max_pages": 5},
]
