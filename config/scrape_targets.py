"""
What the scrapers collect - edit this file to add categories or searches.
No code changes are needed in the scrapers themselves.

Each target produces its own Bronze file:
    bronze/<source>/<category>/dt=YYYY-MM-DD/products_<run>.json

Fields
------
category       : short lowercase name (letters, numbers, "_"), e.g. "mobiles", "laptops".
                 Use the SAME category name for Amazon and Noon so they can be matched later.
amazon         : search_term   -> what you would type in the Amazon search box
                 only_iphones  -> True keeps only real iPhones (drops cases, chargers, ...).
                                  Set False for any other category.
                 max_pages     -> safety limit (None = follow all pages)
noon           : url           -> a Noon category/listing page
                 max_pages     -> how many listing pages to read
"""

AMAZON_TARGETS = [
    {"category": "mobiles", "search_term": "iPhone", "only_iphones": True, "max_pages": None},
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
