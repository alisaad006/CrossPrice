import json
import os
import random
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal, InvalidOperation
from urllib.parse import quote_plus, urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup


# ----------------------------
# Configuration
# ----------------------------

BASE_URL = "https://www.amazon.eg"
DEFAULT_SEARCH_TERM = "iPhone"


def build_search_url(search_term):
    return f"{BASE_URL}/s?k={quote_plus(search_term)}"

# Seconds between two result pages (random in this range). Real users do not
# open page 2 a quarter of a second after page 1.
PAGE_DELAY = (4.0, 8.0)
REQUEST_TIMEOUT = 15

# Set this to an integer if you want a safety limit.
# Leave as None to follow pagination until Amazon has no next page.
MAX_PAGES = None

# Look like a normal desktop Chrome: a bare UA with no other browser headers is
# exactly what Amazon's bot check looks for.
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/157.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9,ar;q=0.8",
    "Accept-Encoding": "gzip, deflate",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "same-origin",
    "Sec-Fetch-User": "?1",
}


# Words that mean the result is NOT a phone, whatever else the title says.
EXCLUDED_TERMS = [
    "case", "cover", "charger", "charging", "cable",
    "screen protector", "protector", "tempered glass",
    "adapter", "holder", "stand", "mount", "wallet",
    "bumper", "keyboard", "earbuds", "headphones", "airpods",
    "watch", "ipad", "macbook", "airtag",
    "جراب", "غطاء", "شاحن", "كابل", "واقي",
    "حماية", "محول", "حامل",
    "ايربودز", "سماعات", "ايباد", "ماك بوك",
]

# Words that appear in real phone titles too ("6.1-inch display", "battery health
# 100%") but also in spare parts. They only reject a title that has NO storage size:
# a phone title says "256GB", a replacement screen does not.
WEAK_EXCLUDED_TERMS = [
    "replacement", "battery", "screen", "display",
    "بطارية", "شاشة",
]

# "case for iPhone 15", "compatible with iPhone 16" -> an accessory
_FOR_IPHONE_RE = re.compile(r"\b(?:for|compatible with|fits)\s+(?:apple\s+)?(?:iphone|آيفون|ايفون)|(?:^|\s)لـ?(?:آيفون|ايفون)")


def _term_regex(terms):
    """English terms match whole words only ("stand" must not hit "standard");
    Arabic terms match anywhere (they carry prefixes like ال)."""
    english = [t for t in terms if t.isascii()]
    arabic = [t for t in terms if not t.isascii()]
    parts = []
    if english:
        parts.append(r"\b(?:" + "|".join(re.escape(t) for t in english) + r")(?:s|es)?\b")
    parts += [re.escape(t) for t in arabic]
    return re.compile("|".join(parts), re.IGNORECASE)


_EXCLUDED_RE = _term_regex(EXCLUDED_TERMS)
_WEAK_EXCLUDED_RE = _term_regex(WEAK_EXCLUDED_TERMS)
_STORAGE_IN_TITLE_RE = re.compile(r"\d+\s*(?:gb|tb|جيجا|تيرا)", re.IGNORECASE)
# iPhone 13 / 16e / 15 Pro Max / Air / Duo / SE / X / XR / XS
_IPHONE_MODEL_RE = re.compile(r"(?:iphone|آيفون|ايفون)\s*(?:se|air|duo|xr|xs|x|\d{1,2})(?:e)?\b", re.IGNORECASE)


# ----------------------------
# HTTP
# ----------------------------

def create_session(warm_up=True):
    """One requests session for the whole job (all search terms share its cookies).

    warm_up: open the home page first, like a person would, so Amazon sets its
    session cookies before the first search.
    """
    session = requests.Session()
    session.headers.update(HEADERS)
    if warm_up:
        try:
            session.get(BASE_URL, timeout=REQUEST_TIMEOUT)
            time.sleep(random.uniform(2, 4))
        except requests.exceptions.RequestException as exc:
            print(f"[AMAZON] home page warm-up failed ({exc}); continuing")
    return session


def _save_debug_page(html, search_term, page_number):
    """Keep a page that had no product cards, to see what Amazon actually sent."""
    folder = Path(os.getenv("AMAZON_DEBUG_DIR", "debug/amazon"))
    folder.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^a-z0-9]+", "_", search_term.lower()).strip("_")
    path = folder / f"{datetime.now():%H%M%S}_{safe}_p{page_number}.html"
    path.write_text(html, encoding="utf-8")
    return path


def is_challenge_page(html):
    """Detect common Amazon CAPTCHA / robot-check pages."""
    text = html.lower()

    challenge_terms = [
        "captcha",
        "robot check",
        "enter the characters you see below",
        "sorry, we just need to make sure you're not a robot",
        "validatecaptcha",
        "automated access",
        # Akamai Bot Manager interstitial ("bm-verify" proof-of-work page)
        "bm-verify",
        "/_sec/verify",
    ]

    return any(term in text for term in challenge_terms)


class AmazonBlocked(Exception):
    """Amazon answered with a bot check instead of results. We never try to solve it:
    the run stops and is retried later (Airflow retry / next night)."""


def fetch_page(session, url):
    """Download one page and return its HTML (raises AmazonBlocked on a bot check)."""
    try:
        response = session.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
    except requests.exceptions.Timeout:
        print(f"Request timed out: {url}")
        return None
    except requests.exceptions.ConnectionError as exc:
        print(f"Connection error: {exc}")
        return None
    except requests.exceptions.HTTPError as exc:
        print(f"HTTP error: {exc}")
        return None
    except requests.exceptions.RequestException as exc:
        print(f"Request failed: {exc}")
        return None

    if is_challenge_page(response.text):
        print("Amazon returned a bot-check / CAPTCHA page. No bypass is attempted; stopping.")
        raise AmazonBlocked(url)

    return response.text


# ----------------------------
# Helpers
# ----------------------------

def clean_text(text):
    """Normalize whitespace in scraped text."""
    if not text:
        return None

    return " ".join(text.split()).strip()


def normalize_digits(text):
    """Convert Arabic/Persian digits to normal ASCII digits."""
    if not text:
        return text

    translation = str.maketrans(
        "٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
        "01234567890123456789",
    )

    return text.translate(translation)


def parse_number(text):
    """
    Convert a price-like string into a float.

    Examples:
        'EGP 49,999.00' -> 49999.0
        '49,999.00 جنيه' -> 49999.0
    """
    if not text:
        return None

    text = normalize_digits(text)

    # Keep digits, commas and periods.
    value = re.sub(r"[^\d,.]", "", text)

    if not value:
        return None

    # Amazon Egypt normally displays prices like:
    # 49,999.00
    #
    # If both separators exist, the final separator is treated
    # as the decimal separator.
    if "," in value and "." in value:
        if value.rfind(".") > value.rfind(","):
            value = value.replace(",", "")
        else:
            value = value.replace(".", "").replace(",", ".")
    elif "," in value:
        # Treat comma as a decimal separator only when it looks
        # like one (e.g. 123,45). Otherwise it is a thousands separator.
        if len(value.rsplit(",", 1)[-1]) == 2:
            value = value.replace(".", "").replace(",", ".")
        else:
            value = value.replace(",", "")
    elif value.count(".") > 1:
        value = value.replace(".", "")

    try:
        return float(Decimal(value))
    except (InvalidOperation, ValueError):
        return None


def parse_rating(text):
    """Extract a numeric rating such as 4.5 from an aria-label."""
    if not text:
        return None

    match = re.search(r"(\d+(?:\.\d+)?)\s*out of 5", text, re.IGNORECASE)

    if not match:
        match = re.search(r"(\d+(?:\.\d+)?)", text)

    return float(match.group(1)) if match else None


def normalize_url(url):
    """
    Convert an Amazon URL to a clean canonical URL.

    Tracking/query parameters are removed.
    """
    if not url:
        return None

    absolute_url = urljoin(BASE_URL, url)

    parts = urlsplit(absolute_url)

    # Keep only scheme, hostname and path.
    clean = urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            parts.path,
            "",
            "",
        )
    )

    return clean.rstrip("/")


def extract_asin(card):
    """Get the ASIN from the search-result card."""
    asin = card.get("data-asin")

    if asin:
        return asin.strip()

    # Fallback: try to find /dp/ASIN in a product link.
    link = card.select_one("h2 a[href*='/dp/']")
    if not link:
        link = card.select_one("a[href*='/dp/']")

    if link:
        match = re.search(r"/dp/([A-Z0-9]{10})", link.get("href", ""))
        if match:
            return match.group(1)

    return None


# ----------------------------
# Product filtering
# ----------------------------

def is_iphone_title(title):
    """
    Decide whether a title is an actual iPhone (not a case, cable, screen...).

    Accepted: "Apple iPhone 16e 128GB", "iPhone 15 Pro Max 256GB 6.7-inch display",
              "Apple iPhone Air (256 GB)", "آيفون 14 128 جيجا"
    Rejected: "Spigen case for iPhone 15", "iPhone 13 replacement screen",
              "iPhone 16 battery", "AirPods Pro"
    """
    if not title:
        return False

    normalized = normalize_digits(title).lower()

    if not any(word in normalized for word in ("iphone", "آيفون", "ايفون")):
        return False
    if _FOR_IPHONE_RE.search(normalized):
        return False
    if _EXCLUDED_RE.search(normalized):
        return False
    if not _STORAGE_IN_TITLE_RE.search(normalized) and _WEAK_EXCLUDED_RE.search(normalized):
        return False

    # Require an identifiable model (iPhone 13, 16e, Air, SE, X ...).
    return _IPHONE_MODEL_RE.search(normalized) is not None


# ----------------------------
# Product parsing
# ----------------------------

def is_relevant_title(title, only_iphones):
    """iPhone targets use the strict iPhone filter; other categories accept any titled product."""
    if not title:
        return False
    return is_iphone_title(title) if only_iphones else True


def parse_product(card, scraped_at, category="mobiles", only_iphones=True, rejected=None):
    """
    Parse one Amazon search-result card.

    Amazon's search result cards are identified by:
        data-component-type="s-search-result"

    The ASIN is normally stored in:
        data-asin
    """
    try:
        asin = extract_asin(card)

        if not asin:
            return None

        # Current Amazon search results normally expose the title
        # inside an h2/span.
        title_element = card.select_one(
            "h2 a span, h2 span.a-text-normal, h2 span"
        )

        title = clean_text(
            title_element.get_text(" ", strip=True)
            if title_element
            else None
        )

        if not is_relevant_title(title, only_iphones):
            if rejected is not None and title:
                rejected.append(title)
            return None

        # Amazon's .a-offscreen element contains the complete
        # formatted price and is preferable to parsing the
        # visually separated whole/fraction elements.
        price_element = card.select_one(
            ".a-price:not(.a-text-price) .a-offscreen, "
            ".a-price .a-offscreen"
        )

        price_text = (
            price_element.get_text(" ", strip=True)
            if price_element
            else None
        )

        # Bronze keeps the raw text (e.g. "EGP 49,999.00").
        # parse_number() is kept for the Silver cleaning step.

        # Rating is usually exposed through aria-label:
        # "4.5 out of 5 stars"
        rating_element = card.select_one(
            "[aria-label*='out of 5 stars'], "
            "i.a-icon-star span.a-icon-alt"
        )

        rating_text = (
            rating_element.get("aria-label")
            if rating_element
            else None
        )

        if not rating_text and rating_element:
            rating_text = rating_element.get_text(" ", strip=True)

        # Raw text (e.g. "4.5 out of 5 stars"), parsed later in Silver.

        # Product image.
        image_element = card.select_one("img.s-image, img[data-image-index]")

        image_url = None

        if image_element:
            image_url = (
                image_element.get("src")
                or image_element.get("data-src")
                or image_element.get("data-lazy-src")
            )

        # Product URL.
        link_element = card.select_one(
            "h2 a[href*='/dp/'], a[href*='/dp/']"
        )

        product_url = None

        if link_element:
            product_url = normalize_url(link_element.get("href"))

        if not product_url:
            product_url = f"{BASE_URL}/dp/{asin}"

        # Search result pages generally expose availability text
        # when stock information is available.
        card_text = clean_text(card.get_text(" ", strip=True)) or ""

        availability = None

        availability_patterns = [
            r"(In Stock)",
            r"(Only \d+ left in stock - order soon\.)",
            r"(Usually ships within [^.]+)",
            r"(متوفر)",
            r"(متبقي \d+ فقط)",
        ]

        for pattern in availability_patterns:
            match = re.search(pattern, card_text, re.IGNORECASE)
            if match:
                availability = clean_text(match.group(1))
                break

        # Amazon Egypt prices are expected to be EGP.
        currency = "EGP" if price_text else None

        return {
            "title": title,
            "price": price_text,
            "currency": currency,
            "url": product_url,
            "source": "amazon",
            "category": category,
            "source_product_id": asin,
            "scraped_at": scraped_at,
            "availability": availability,
            "rating": rating_text,
            "image_url": image_url,
        }

    except Exception as exc:
        # A malformed product should not stop the entire scrape.
        print(f"Skipping product because it could not be parsed: {exc}")
        return None


def parse_products(html, scraped_at, category="mobiles", only_iphones=True, rejected=None):
    """Parse all Amazon product cards from one search-results page.
    Titles dropped by the filter are appended to `rejected` (if given)."""
    soup = BeautifulSoup(html, "html.parser")

    # This is Amazon's main search-result container.
    cards = soup.select(
        'div[data-component-type="s-search-result"]'
    )

    products = []

    for card in cards:
        product = parse_product(card, scraped_at, category, only_iphones, rejected)

        if product:
            products.append(product)

    return products, soup


# ----------------------------
# Pagination
# ----------------------------

def get_next_page(soup):
    """
    Find Amazon's next-page link.

    The usual selector is:
        a.s-pagination-next
    """
    next_link = soup.select_one(
        "a.s-pagination-next:not(.s-pagination-disabled)"
    )

    if not next_link:
        return None

    href = next_link.get("href")

    if not href:
        return None

    # Keep the query string: it carries the search (?k=iPhone&page=2).
    # normalize_url() would strip it and send page 2 to an empty search.
    return urljoin(BASE_URL, href)


# ----------------------------
# Scraping
# ----------------------------

def scrape_amazon(search_term=DEFAULT_SEARCH_TERM, category="mobiles",
                  only_iphones=True, max_pages=MAX_PAGES, session=None):
    """Scrape one search across its pages.

    Pass the same `session` for several searches so they share cookies (looks like
    one person browsing instead of many new visitors).
    """
    session = session or create_session()
    referer = BASE_URL + "/"

    products = []
    seen_ids = set()
    seen_pages = set()
    rejected = []

    current_url = build_search_url(search_term)
    page_number = 1

    print(f"Starting Amazon.eg scraper: '{search_term}' (category={category})...")
    print()

    while current_url:
        if max_pages is not None and page_number > max_pages:
            print(f"Reached configured page limit: {max_pages}")
            break

        if current_url in seen_pages:
            print("Pagination loop detected. Stopping.")
            break

        seen_pages.add(current_url)

        print(f"Scraping page {page_number}...")

        session.headers["Referer"] = referer
        html = fetch_page(session, current_url)

        if html is None:
            print("Could not retrieve the page. Stopping.")
            if page_number > 1:
                print(f"WARNING: run is partial - stopped at page {page_number}.")
            break

        # UTC with an explicit timezone - same format as the Noon scraper.
        scraped_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

        page_products, soup = parse_products(
            html,
            scraped_at,
            category,
            only_iphones,
            rejected,
        )

        cards = len(soup.select('div[data-component-type="s-search-result"]'))
        if cards == 0:
            # A results page with no product cards at all is not "no results":
            # Amazon served a different page (soft block / bot check).
            title = soup.title.get_text(strip=True) if soup.title else "?"
            path = _save_debug_page(html, search_term, page_number)
            print(f"[AMAZON] page {page_number} has NO product cards (page title: {title!r}, "
                  f"{len(html):,} bytes) - probably blocked. Saved to {path}")
            break

        print(f"Found {len(page_products)} relevant products (of {cards} results).")

        for product in page_products:
            # The ASIN is the deduplication key.
            product_id = product["source_product_id"] or product["url"]

            if product_id in seen_ids:
                continue

            seen_ids.add(product_id)
            products.append(product)

        next_url = get_next_page(soup)

        if not next_url:
            print("No more pages.")
            break

        time.sleep(random.uniform(*PAGE_DELAY))

        referer = current_url
        current_url = next_url
        page_number += 1

    print()
    print(f"Total unique products: {len(products)}  (filtered out: {len(set(rejected))} titles)")
    # AMAZON_SHOW_REJECTED=true prints what the filter dropped, to check no phone is lost
    if os.getenv("AMAZON_SHOW_REJECTED", "false").lower() == "true":
        for title in sorted(set(rejected)):
            print(f"   [rejected] {title[:110]}")

    return products


# ----------------------------
# JSON output
# ----------------------------

def save_to_json(products, filename="iphone.json"):
    """Save products as one UTF-8 JSON array."""
    with open(filename, "w", encoding="utf-8") as file:
        json.dump(
            products,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print(f"Saved results to {filename}")


# ----------------------------
# Main
# ----------------------------

def main():
    products = scrape_amazon()
    save_to_json(products)


if __name__ == "__main__":
    main()
