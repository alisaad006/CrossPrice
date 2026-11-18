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
    (r"\bapple\b|\biphone\b", "Apple"),
    (r"\bsamsung\b|\bgalaxy\b", "Samsung"),
    (r"\bxiaomi\b|\bredmi\b|\bpoco\b", "Xiaomi"),
    (r"\bgoogle\b|\bpixel\b", "Google"),
    (r"\bhuawei\b", "Huawei"),
    (r"\bhonor\b", "Honor"),
    (r"\boppo\b", "Oppo"),
    (r"\brealme\b", "Realme"),
    (r"\bvivo\b", "Vivo"),
    (r"\binfinix\b", "Infinix"),
    (r"\btecno\b", "Tecno"),
    (r"\bnokia\b", "Nokia"),
    (r"\bmotorola\b|\bmoto\s+g\d", "Motorola"),
    (r"\boneplus\b", "OnePlus"),
    (r"\bnothing\s+phone\b", "Nothing"),
]

# iPhone 16e / 17 Pro Max / Air / SE / Duo / XR ...
_IPHONE_RE = re.compile(
    r"\biphone\s*(?P<gen>\d{1,2}|air|se|duo|xs|xr|x)(?P<e>e)?\b"
    r"(?:\s*(?P<suffix>pro\s*max|pro|plus|mini))?",
    re.I,
)
_GALAXY_RE = re.compile(
    r"\bgalaxy\s+(?P<name>z\s*(?:fold|flip)\s*\d+|s\d{2}|a\d{2}|m\d{2}|note\s*\d+)"
    r"(?:\s*(?P<suffix>ultra|plus|\+|fe|edge))?",
    re.I,
)
_STORAGE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(TB|GB|terabytes?|gigabytes?)\b", re.I)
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

def _storage(title: str):
    sizes = []
    for number, unit in _STORAGE_RE.findall(title):
        gb = float(number) * (1024 if unit.lower().startswith("t") else 1)
        sizes.append(int(gb))
    if not sizes:
        return None, None
    gb = max(sizes)  # RAM ("8GB RAM") is always smaller than storage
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
    match = _GALAXY_RE.search(title)
    if match:
        parts = re.sub(r"(?i)z\s*(fold|flip)\s*(\d+)", r"Z \1 \2", match.group("name")).split()
        name = " ".join(p.upper() if re.fullmatch(r"[a-z]\d*", p, re.I) else p.capitalize() for p in parts)
        model = f"Galaxy {name}"
        suffix = match.group("suffix")
        if suffix:
            model += " " + {"+": "Plus", "fe": "FE"}.get(suffix.lower(), suffix.capitalize())
        return model
    return None


def parse_title(title: Any) -> dict:
    """Extract product attributes from a listing title."""
    title = re.sub(r"\s+", " ", title).strip() if isinstance(title, str) else ""
    lower = title.lower()

    brand = next((name for pattern, name in _BRANDS if re.search(pattern, title, re.I)), None)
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

    return {
        "source": source,
        "category": product.get("category") or category,
        "source_product_id": product.get("source_product_id") or product_id_from_url(url, source),
        "title": title_clean,
        **parse_title(title_clean),
        "price": clean_price(product.get("price")),
        "currency": normalize_currency(product.get("currency"), product.get("price")),
        "rating": clean_rating(rating_raw),
        "stock_status": stock_status(product.get("availability")),
        "url": canonical_url(url),
        "image_url": product.get("image_url") or product.get("image"),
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
