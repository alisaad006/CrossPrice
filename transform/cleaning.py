"""Shared cleaning logic for CrossPrice Amazon and Noon records.

One place for the rules, used two ways:
  * plain Python  : clean_product() / clean_records()  (tests, quick scripts)
  * Spark (Silver): spark_jobs/silver_cleaning.py calls parse_title() and the
                    helpers below, so the rules are never written twice.

Every function takes the raw Bronze value and never raises on bad input:
anything that can't be understood becomes None, and validation decides what
goes to quarantine.
"""

import re
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

# ---------------------------------------------------------------------------
# Reference lists
# ---------------------------------------------------------------------------

# Longest names are matched first, so "Black Titanium" wins over "Black".
COLORS = [
    # titanium finishes
    "Natural Titanium", "Desert Titanium", "Black Titanium", "White Titanium",
    "Blue Titanium",
    # Samsung writes the material first
    "Titanium Black", "Titanium Gray", "Titanium Silver", "Titanium Blue",
    "Titanium Silverblue", "Titanium Jetblack", "Titanium Whitesilver",
    "Blue Shadow", "Silver Shadow", "Jet Black",
    # recent iPhone colours
    "Cosmic Orange", "Deep Blue", "Mist Blue", "Light Gold", "Star White",
    "Sky Blue", "Cloud White", "Space Black", "Space Gray", "Space Grey",
    "Sierra Blue", "Alpine Green", "Pacific Blue", "Midnight Green",
    "Ultramarine", "Midnight", "Starlight", "Graphite", "Burgundy", "Lavender",
    "Glacier", "Sage Green", "Night Sky", "Sage", "Saga", "Teal",
    # generic colours
    "Silver", "Gold", "White", "Black", "Blue", "Pink", "Green", "Yellow",
    "Purple", "Red", "Orange", "Gray", "Grey",
]
_COLOR_PATTERNS = [
    (c, re.compile(r"\b" + re.escape(c).replace(r"\ ", r"\s+") + r"\b", re.I))
    for c in sorted(COLORS, key=len, reverse=True)
]
_COLOR_ALIASES = {"Grey": "Gray", "Space Grey": "Space Gray",
                  "Saga": "Sage"}  # Amazon typo seen in real titles

# brand name -> canonical brand; product families imply the brand too.
_BRANDS = [
    (r"\bapple\b|\biphone\b|ايفون|آيفون|ابل", "Apple"),
    (r"\bsamsung\b|\bgalaxy\b|سامسونج|سامسونغ|جالاكسي|جالكسي", "Samsung"),
    (r"\bxiaomi\b|\bredmi\b|\bpoco\b|شاومي|ريدمي", "Xiaomi"),
    (r"\bgoogle\b|\bpixel\b", "Google"),
    (r"\bhuawei\b|هواوي", "Huawei"),
    (r"\bhonor\b|هونر", "Honor"),
    (r"\boppo\b|اوبو|أوبو", "Oppo"),
    (r"\brealme\b|ريلمي", "Realme"),
    (r"\bvivo\b|فيفو", "Vivo"),
    (r"\binfinix\b|انفينكس|إنفينكس", "Infinix"),
    (r"\btecno\b", "Tecno"),
    (r"\bnokia\b", "Nokia"),
    (r"\bmotorola\b|\bmoto\s+g\d", "Motorola"),
    (r"\boneplus\b", "OnePlus"),
    (r"\bnothing\s+phone\b", "Nothing"),
]

# iPhone 16e / 17 Pro Max / Air / SE / Duo / XR ...
_IPHONE_RE = re.compile(
    r"(?:\biphone|آيفون|ايفون)\s*(?P<gen>\d{1,2}|air|se|duo|xs|xr|x)(?P<e>e)?\b"
    r"(?:\s*(?P<suffix>pro\s*max|pro|plus|mini))?",
    re.I,
)
_STORAGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(TB|GB|terabytes?|gigabytes?|تيرا|جيجا)(?:\b|بايت|\s|$)"
                         r"|(1[6-9]|[2-9]\d|\d{3,4})\s*(G)\b", re.I)      # "12G+256G" (not "5G": that is the network)
# "expandable up to 1TB", "supports microSD up to 2TB": not the phone's own storage
_EXPANDABLE_RE = re.compile(r"(?:up\s*to|expand\w*|support\w*|micro\s*sd|sd\s*card|memory\s*card)\W*(?:\w+\W+){0,3}$", re.I)

# ---- phones of the other brands: "<line> <number><letters> <suffixes>"
# Each brand: (regex with a <line> and a <num> group, how the line is written in the model name).
# The model name always says the line ("Galaxy A56", "Redmi Note 14 Pro+", "Oppo Reno 14 F"), so it
# reads on its own and does not clash between brands.
_SUFFIX_WORDS = {
    "pro": "Pro", "max": "Max", "plus": "Plus", "ultra": "Ultra", "lite": "Lite", "fe": "FE", "edge": "Edge",
    "neo": "Neo", "prime": "Prime", "mini": "Mini", "play": "Play", "smart": "Smart", "power": "Power",
}
_NUM = r"(?P<num>\d{1,3}[a-z]{0,2}|[a-z]\d{1,3}[a-z]{0,2})"
_LINES = {
    "Samsung": (re.compile(r"(?:galaxy|جالاكسي|جالكسي|samsung)\s*(?P<line>z\s*fold|z\s*flip|note|[asmfz])\s*(?P<num>\d{1,3}[a-z]?)\b", re.I),
                lambda line: "Galaxy " + (re.sub(r"(?i)z\s*(fold|flip)", lambda m: "Z " + m.group(1).capitalize(), line)
                                          if len(line) > 1 else line.upper())),
    "Xiaomi": (re.compile(r"\b(?P<line>redmi\s+note|redmi|poco|xiaomi|mi)\s*" + _NUM + r"\b", re.I),
               lambda line: {"redmi note": "Redmi Note", "redmi": "Redmi", "poco": "Poco"}.get(re.sub(r"\s+", " ", line.lower()), "Xiaomi")),
    "Oppo": (re.compile(r"\boppo\s+(?P<line>reno|find\s*x|find\s*n|find|a|k|f)\s*(?P<num>\d{1,3}[a-z]{0,2})\b", re.I),
             lambda line: "Oppo " + {"reno": "Reno", "find x": "Find X", "findx": "Find X", "find n": "Find N", "findn": "Find N",
                                     "find": "Find"}.get(re.sub(r"\s+", " ", line.lower()), line.upper())),
    "Huawei": (re.compile(r"\b(?P<line>nova\s*y|nova|pura|mate\s*x|mate|p|y)\s*(?P<num>\d{1,3}[a-z]{0,2})\b", re.I),
               lambda line: "Huawei " + {"nova y": "nova Y", "novay": "nova Y", "nova": "nova", "pura": "Pura", "mate x": "Mate X",
                                         "matex": "Mate X", "mate": "Mate"}.get(re.sub(r"\s+", " ", line.lower()), line.upper())),
    "Realme": (re.compile(r"\brealme\s+(?P<line>note|gt|narzo|c|p)?\s*(?P<num>\d{1,3}[a-z]{0,2})\b", re.I),
               lambda line: "Realme" + ("" if not line else " " + {"note": "Note", "gt": "GT", "narzo": "Narzo"}.get(line.lower(), line.upper()))),
    "Honor": (re.compile(r"\bhonor\s+(?P<line>magic\s*v|magic|play|x)?\s*(?P<num>\d{1,3}[a-z]{0,2})\b", re.I),
              lambda line: "Honor" + ("" if not line else " " + {"magic v": "Magic V", "magicv": "Magic V", "magic": "Magic",
                                                                  "play": "Play"}.get(re.sub(r"\s+", " ", line.lower()), line.upper()))),
    "Vivo": (re.compile(r"\bvivo\s+(?P<line>y|v|x|t)\s*(?P<num>\d{1,3}[a-z]{0,2})\b", re.I),
             lambda line: "Vivo " + line.upper()),
    "Infinix": (re.compile(r"\binfinix\s+(?P<line>hot|note|smart|zero|gt)\s*(?P<num>\d{1,3}[a-z]{0,2}|edge|flip|ultra)\b", re.I),
                lambda line: "Infinix " + ("GT" if line.lower() == "gt" else line.capitalize())),
}
# letters glued to the number that are part of the name ("15C", "X9c", "A3x", "13i", "60i") stay;
# "5g"/"4g" glued to a number is the network, not the name
_NETWORK_RE = re.compile(r"^(\d+)[45]g$", re.I)
_UNIT_AFTER_RE = re.compile(r"\s*(?:gb|tb|mah|w\b|mm|hz|mp|inch|\"|جيجا|تيرا)", re.I)
_VERSION_RE = re.compile(
    r"\b(middle\s+east|international|global|ksa|uae|egypt|us|uk|japan|hk|china)"
    r"\s+(?:version|specs?)\b",
    re.I,
)
_NOISE_TOKENS = ("tax paid but", "8 or more", "max 2 at a time")

_AMAZON_ID_RE = re.compile(r"/(?:dp|gp/product)/([A-Z0-9]{10})")
_NOON_ID_RE = re.compile(r"/([A-Za-z0-9]+)/p(?:/|\?|$)")


# ---------------------------------------------------------------------------
# Values
# ---------------------------------------------------------------------------

def clean_price(value: Any):
    """'EGP 74,426.37' / '49,184' / 86999.0 -> 74426.37 (float). Bad -> None.

    Negative or zero prices are kept so validation can reject them visibly.
    """
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return round(float(value), 2)
    text = re.sub(r"[^0-9.\-]", "", str(value))
    if not text:
        return None
    try:
        return round(float(Decimal(text)), 2)
    except (InvalidOperation, ValueError):
        return None


def clean_rating(value: Any):
    """'4.6 out of 5 stars, rating details' / '4.5' / 4.5 -> 4.6. Bad -> None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    match = re.search(r"\d+(?:\.\d+)?", str(value))
    return float(match.group(0)) if match else None


def normalize_timestamp(value: Any):
    """Return an ISO-8601 timestamp in UTC, e.g. '2026-10-08T19:24:49+00:00'.

    Values with an offset are converted to UTC. Values without one come from the
    old Noon scraper, which wrote datetime.now(timezone.utc) without the offset,
    so they are UTC already. Unparseable values -> None.
    """
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")


# Backwards-compatible name used in the first version of this module.
_normalize_timestamp = normalize_timestamp


def normalize_source(value: Any):
    """'amazon.eg' / 'Amazon' / ' noon ' -> 'amazon' / 'noon'."""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip().lower()
    for name in ("amazon", "noon"):
        if text.startswith(name):
            return name
    return text


def product_id_from_url(url: Any, source: Any = None):
    """ASIN from Amazon '/dp/XXXXXXXXXX', SKU from Noon '/<SKU>/p/'."""
    if not isinstance(url, str):
        return None
    src = normalize_source(source) or ""
    if src == "amazon" or "amazon." in url:
        match = _AMAZON_ID_RE.search(url)
    else:
        match = _NOON_ID_RE.search(url)
    return match.group(1) if match else None


def canonical_url(url: Any):
    """Drop tracking parts so the same product always has the same URL."""
    if not isinstance(url, str) or not url.strip():
        return None
    url = url.strip().split("?")[0].split("#")[0]
    asin = _AMAZON_ID_RE.search(url)
    if asin and "amazon." in url:
        host = re.match(r"https?://[^/]+", url)
        return f"{host.group(0) if host else 'https://www.amazon.eg'}/dp/{asin.group(1)}"
    return url


def stock_status(availability: Any):
    """Raw availability text -> in_stock / low_stock / out_of_stock / unknown."""
    if availability is None:
        return "unknown"
    if isinstance(availability, bool):
        return "in_stock" if availability else "out_of_stock"
    text = str(availability).strip().lower()
    if not text:
        return "unknown"
    if re.search(r"out of stock|unavailable|sold out|غير متوفر|نفذ", text):
        return "out_of_stock"
    if re.search(r"only\s+\d+|\d+\s+left|few left|low stock|متبقي", text):
        return "low_stock"
    if re.search(r"in stock|available|متوفر", text):
        return "in_stock"
    return "unknown"


def normalize_currency(currency: Any, price_raw: Any = None):
    text = f"{currency or ''} {price_raw or ''}".upper()
    for code in ("EGP", "USD", "AED", "SAR"):
        if code in text:
            return code
    if "$" in text:
        return "USD"
    if "جنيه" in text or "ج.م" in text:
        return "EGP"
    return "EGP" if price_raw not in (None, "") else None


# ---------------------------------------------------------------------------
# Title
# ---------------------------------------------------------------------------

_RAM_AFTER_RE = re.compile(r"^\s*(?:\(\s*\d+\s*\+\s*\d+\s*\)\s*)?(?:ram|رام)\b", re.I)    # "8GB RAM", "16GB(8+8)RAM"
# "RAM 8GB", "رام 8 جيجا" - but not "8GB RAM 256GB", where that RAM already belongs to the 8GB
_RAM_BEFORE_RE = re.compile(r"(?P<owner>\d+\s*(?:gb|g|جيجا)\s*(?:\(\s*\d+\s*\+\s*\d+\s*\)\s*)?)?(?:ram|رام)\s*[:\-]?\s*$", re.I)
# Noon sometimes writes the storage bare after the RAM: "12GB RAM 512 5G", "12GB RAM 256B"
_BARE_AFTER_RAM_RE = re.compile(r"(?:ram|رام)\s*[,+/]?\s*(32|64|128|256|512)\s*b?\b", re.I)


def _storage(title: str):
    sizes = []
    for m in _STORAGE_RE.finditer(title):
        if _EXPANDABLE_RE.search(title[max(0, m.start() - 40):m.start()]):
            continue                                   # "expandable up to 1TB" is a memory card
        before = _RAM_BEFORE_RE.search(title[max(0, m.start() - 24):m.start()])
        if _RAM_AFTER_RE.match(title[m.end():]) or (before and not before.group("owner")):
            continue                                   # "8GB RAM" / "RAM 8GB" is memory, not storage
        number, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), "GB")
        gb = float(number) * (1024 if unit.lower().startswith("t") or unit.startswith("ت") else 1)
        sizes.append(int(gb))
    if not sizes:
        bare = _BARE_AFTER_RAM_RE.search(title)
        if bare:
            sizes.append(int(bare.group(1)))
    if not sizes:
        return None, None                              # only the RAM is known: better quarantined than wrong
    gb = max(sizes)  # "4GB+128GB": the bigger one is the storage
    label = f"{gb // 1024}TB" if gb >= 1024 and gb % 1024 == 0 else f"{gb}GB"
    return label, gb


def _model(title: str, brand):
    match = _IPHONE_RE.search(title)
    if match:
        gen = match.group("gen")
        gen = gen.upper() if gen.lower() in ("se", "xs", "xr", "x") else (
            gen.capitalize() if not gen.isdigit() else gen)
        model = f"iPhone {gen}"
        if match.group("e"):
            model += "e"                      # iPhone 16e is its own model
        if match.group("suffix"):
            suffix = re.sub(r"\s+", " ", match.group("suffix")).title()
            model += f" {suffix}"
        return model
    if brand in _LINES:
        return _android_model(title, brand)
    return None


def _android_model(title: str, brand: str):
    """'Samsung Galaxy S25 Ultra 5G 12GB 512GB' -> 'Galaxy S25 Ultra'; 'Xiaomi Redmi Note 14 Pro+ 5G' ->
    'Redmi Note 14 Pro+'; 'OPPO Reno14 F 5G' -> 'Oppo Reno 14 F'; 'Infinix HOT 60i' -> 'Infinix Hot 60i'."""
    rx, line_name = _LINES[brand]
    text = re.sub(r"\s+", " ", title)
    for match in rx.finditer(text):
        num = match.group("num")
        if num.isalpha():                                 # "Infinix Note Edge": a name, not a number
            return f"{line_name(match.group('line') or '')} {num.capitalize()}" + _suffixes(text[match.end():], brand)
        if _NETWORK_RE.match(num):
            num = _NETWORK_RE.match(num).group(1)
        if _UNIT_AFTER_RE.match(text[match.end():]):            # "512GB", "5000mAh", "120Hz": not a model number
            continue
        line = match.group("line") or ""
        rest = text[match.end():]
        # Noon also writes the words the other way round: "Redmi 17 Note" is the Redmi Note 17
        after_note = re.match(r"\s+note\b", rest, re.I)
        if brand == "Xiaomi" and line.lower() == "redmi" and after_note:
            line, rest = "redmi note", rest[after_note.end():]
        head = line_name(line)
        # a one-letter line is written together with its number: Galaxy A56, Oppo A5, Vivo Y29, Honor X9c, Mate X6
        glue = bool(re.search(r"(?:^|\s)[a-z]$", head, re.I))
        name = f"{head}{'' if glue else ' '}{_num_case(num, brand)}"
        name += _suffixes(rest, brand)
        return re.sub(r"\s+", " ", name).strip()
    return None


def _num_case(num: str, brand: str) -> str:
    """Letters after the number as the brand writes them: Redmi 15C / Xiaomi 15T, but Honor X9c, Vivo Y19s, nova 13i."""
    m = re.fullmatch(r"([a-z]?)(\d+)([a-z]*)", num, re.I)
    if not m:
        return num
    lead, digits, letters = m.groups()
    if brand == "Oppo" and letters.lower() == "f":
        return lead.upper() + digits + " F"              # Noon writes both "Reno 15F" and "Reno 15 F"
    letters = letters.upper() if brand == "Xiaomi" else letters.lower()
    return lead.upper() + digits + letters


def _suffixes(rest: str, brand: str) -> str:
    """Words right after the number that belong to the name: Pro, Pro+, Ultra, FE, F, Plus ..."""
    out = []
    for word in re.findall(r"[a-z]+\+?|\+", rest.lower())[:4]:
        plus = word.endswith("+") and word != "+"
        base = word.rstrip("+")
        if word == "+":
            out.append("Plus" if brand == "Samsung" else "+")
        elif base in ("smart", "play", "power") and re.search(r"\b%s\s*phones?\b|\bplay\s+(?:store|support|services)" % base, rest.lower()):
            break                                       # "Smart Phone", "Google Play Support"
        elif base in _SUFFIX_WORDS and not (base == "max" and "Pro" not in out and brand != "Huawei"):
            out.append(_SUFFIX_WORDS[base] + ("+" if plus else ""))
        elif base == "f" and brand == "Oppo":
            out.append("F")
        elif base in ("5g", "g") or base == "":
            continue
        else:
            break
    joined = " ".join(out).replace(" +", "+")
    return (" " + joined) if joined else ""


def parse_title(title: Any) -> dict:
    """Extract product attributes from a listing title."""
    title = re.sub(r"\s+", " ", title).strip() if isinstance(title, str) else ""
    lower = title.lower()

    # the brand named FIRST in the title ("OPPO Reno 16 ... with Google Play" is an Oppo)
    found = [(m.start(), name) for pattern, name in _BRANDS for m in [re.search(pattern, title, re.I)] if m]
    brand = min(found)[1] if found else None
    storage, storage_gb = _storage(title)

    color = None
    for name, pattern in _COLOR_PATTERNS:
        if pattern.search(title):
            color = _COLOR_ALIASES.get(name, name)
            break

    if re.search(r"\be-?sim\s+only\b", lower):
        sim_type = "eSIM only"
    elif re.search(r"nano\s*(?:-?\s*sim)?\s*(?:\+|&|and)\s*e\s*-?\s*sim", lower):
        sim_type = "Nano SIM + eSIM"
    elif re.search(r"\bdual\s*sim\b", lower):
        sim_type = "Dual SIM"
    elif re.search(r"\bnano\s*-?\s*sim\b", lower):
        sim_type = "Nano SIM"
    elif re.search(r"\be\s*-?\s*sim\b", lower):
        sim_type = "eSIM"
    else:
        sim_type = None

    version_match = _VERSION_RE.search(title)
    if version_match:
        region = re.sub(r"\s+", " ", version_match.group(1))
        region = region.upper() if len(region) <= 3 else region.title()
        version = f"{region} Version"
    else:
        version = None

    if re.search(r"\b(refurbished|renewed)\b", lower):
        condition = "Refurbished"
    elif re.search(r"\b(used|pre-?owned)\b", lower):
        condition = "Used"
    else:
        condition = "New"

    return {
        "brand": brand,
        "model": _model(title, brand),
        "storage": storage,
        "storage_gb": storage_gb,
        "color": color,
        "sim_type": sim_type,
        "version": version,
        "condition": condition,
    }


def title_quality_flags(title: Any, existing=None) -> list:
    flags = list(existing or [])
    text = title.lower() if isinstance(title, str) else ""
    if any(token in text for token in _NOISE_TOKENS) and "title_may_contain_scraping_noise" not in flags:
        flags.append("title_may_contain_scraping_noise")
    return flags


# ---------------------------------------------------------------------------
# Whole record (plain Python)
# ---------------------------------------------------------------------------


# Store page assets that are not a phone photo: Noon's lazy-load placeholder, site icons, logos.
_NOT_A_PHOTO_RE = re.compile(r"media-placeholder|/s/app/|/icons?/|nudges?_icon|sprite|transparent-pixel|grey-pixel|\.svg(\?|$)", re.I)


def clean_image_url(value):
    """A usable product photo URL, or None for empty values, data: URIs, placeholders and icons."""
    if not value or not isinstance(value, str):
        return None
    url = value.strip()
    if url.startswith("//"):
        url = "https:" + url
    if not url.startswith("http") or _NOT_A_PHOTO_RE.search(url):
        return None
    return url


def clean_product(product: dict, category: str = "mobiles") -> dict:
    """Normalize one Amazon/Noon Bronze record. The original values are kept in *_raw."""
    product = dict(product)
    title = product.get("title")
    title_clean = re.sub(r"\s+", " ", title).strip() if isinstance(title, str) else None
    source = normalize_source(product.get("source"))
    url = product.get("url")
    # old Noon files used "rate"; a present-but-empty "rating" must not hide it
    rating_raw = product.get("rating")
    if rating_raw in (None, ""):
        rating_raw = product.get("rate")

    category = product.get("category") or category
    if category == "laptops":                       # laptops: processor + memory + storage (transform/laptops.py)
        from transform.laptops import parse_laptop_title
        attrs = parse_laptop_title(title_clean)
        attrs["color"] = parse_title(title_clean)["color"]
    else:
        attrs = parse_title(title_clean)

    return {
        "source": source,
        "category": category,
        "source_product_id": product.get("source_product_id") or product_id_from_url(url, source),
        "title": title_clean,
        **attrs,
        "price": clean_price(product.get("price")),
        "currency": normalize_currency(product.get("currency"), product.get("price")),
        "rating": clean_rating(rating_raw),
        "stock_status": stock_status(product.get("availability")),
        "url": canonical_url(url),
        "image_url": clean_image_url(product.get("image_url") or product.get("image")),
        "scraped_at": normalize_timestamp(product.get("scraped_at")),
        "quality_flags": title_quality_flags(title, product.get("quality_flags")),
        "price_raw": product.get("price"),
        "availability_raw": product.get("availability"),
        "scraped_at_raw": product.get("scraped_at"),
    }


def clean_records(records, category: str = "mobiles"):
    if not isinstance(records, list):
        raise ValueError("Expected a JSON list of product records.")
    return [clean_product(record, category) for record in records]
