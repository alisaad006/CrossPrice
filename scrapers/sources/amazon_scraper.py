"""
Amazon.eg iPhone scraper.

Place at: scrapers/sources/amazon_scraper.py
Run with: python -m scrapers.run amazon_scraper [--max-pages N] [--dry-run]

The runner owns storage, run_id and timestamps. This module only yields
product dicts. Any problem that makes the run untrustworthy (CAPTCHA, HTTP
failure, an empty/odd page) raises ScrapeIncomplete so the run is recorded
as failed and never reaches the lakehouse.
"""

import random
import re
import time
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from scrapers.errors import ScrapeIncomplete

SOURCE = "amazon_eg"
DATASET = "iphone"


# ----------------------------
# Configuration
# ----------------------------

BASE_URL = "https://www.amazon.eg"
SEARCH_URL = "https://www.amazon.eg/s?k=iPhone"

REQUEST_DELAY = 2
REQUEST_TIMEOUT = 15
MAX_ATTEMPTS = 3  # only for timeouts / connection errors
RETRY_DELAY = 5

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/154.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.8",
}

# Words that usually indicate an accessory rather than an actual iPhone.
EXCLUDED_TERMS = [
    "case",
    "cover",
    "charger",
    "charging",
    "cable",
    "screen protector",
    "protector",
    "tempered glass",
    "privacy glass",
    "glass protector",
    "screen guard",
    "lens protector",
    "replacement",
    "battery",
    "screen",
    "display",
    "adapter",
    "holder",
    "stand",
    "mount",
    "wallet",
    "bumper",
    "keyboard",
    "earbuds",
    "headphones",
    "airpods",
    "watch",
    "ipad",
    "macbook",
    "airtag",
    "جراب",
    "غطاء",
    "شاحن",
    "كابل",
    "واقي",
    "حماية",
    "بطارية",
    "شاشة",
    "محول",
    "حامل",
    "ايربودز",
    "سماعات",
    "ايباد",
    "ماك بوك",
]

CHALLENGE_TERMS = [
    "captcha",
    "robot check",
    "enter the characters you see below",
    "sorry, we just need to make sure you're not a robot",
    "validatecaptcha",
    "automated access",
]


# ----------------------------
# HTTP
# ----------------------------


def create_session():
    session = requests.Session()
    session.headers.update(HEADERS)
    return session


def is_challenge_page(html):
    text = html.lower()
    return any(term in text for term in CHALLENGE_TERMS)


def fetch_page(session, url):
    """
    Download one page and return its HTML.

    Raises ScrapeIncomplete on any failure. Timeouts and connection errors
    are retried a couple of times; HTTP errors and CAPTCHAs are not, because
    hammering Amazon after a block makes things worse.
    """
    response = None

    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = session.get(url, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
            break
        except (
            requests.exceptions.Timeout,
            requests.exceptions.ConnectionError,
        ) as exc:
            if attempt == MAX_ATTEMPTS:
                raise ScrapeIncomplete(
                    f"network error after {MAX_ATTEMPTS} attempts: {url} ({exc})"
                ) from exc
            time.sleep(RETRY_DELAY * attempt)
        except requests.exceptions.RequestException as exc:
            raise ScrapeIncomplete(f"request failed: {url} ({exc})") from exc

    if is_challenge_page(response.text):
        raise ScrapeIncomplete(f"CAPTCHA / robot-check page returned: {url}")

    return response.text


# ----------------------------
# Helpers
# ----------------------------


def clean_text(text):
    if not text:
        return None
    return " ".join(text.split()).strip()


def normalize_digits(text):
    """Convert Arabic/Persian digits to ASCII digits."""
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

        'EGP 49,999.00'  -> 49999.0
        '49,999.00 جنيه' -> 49999.0
    """
    if not text:
        return None

    text = normalize_digits(text)
    value = re.sub(r"[^\d,.]", "", text)

    if not value:
        return None

    if "," in value and "." in value:
        if value.rfind(".") > value.rfind(","):
            value = value.replace(",", "")
        else:
            value = value.replace(".", "").replace(",", ".")
    elif "," in value:
        # Comma is a decimal separator only when it looks like one (123,45).
        if len(value.rsplit(",", 1)[-1]) == 2:
            value = value.replace(".", "").replace(",", ".")
        else:
            value = value.replace(",", "")
    elif value.count(".") > 1:
        value = value.replace(".", "")

    try:
        return float(Decimal(value))
    except InvalidOperation, ValueError:
        return None


def parse_rating(text):
    """
    Extract a rating such as 4.5 from '4.5 out of 5 stars' (or the Arabic
    equivalent). Returns None if the text doesn't match, so a stray number
    can never be stored as a rating.
    """
    if not text:
        return None

    text = normalize_digits(text).replace("٫", ".")
    match = re.search(
        r"(\d+(?:[.,]\d+)?)\s*(?:out of|من)\s*5",
        text,
        re.IGNORECASE,
    )

    if not match:
        return None

    rating = float(match.group(1).replace(",", "."))
    return rating if 0 <= rating <= 5 else None


def extract_asin(card):
    asin = card.get("data-asin")

    if asin and asin.strip():
        return asin.strip()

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
    """True if the title is an actual iPhone (model required, accessories rejected)."""
    if not title:
        return False

    normalized = normalize_digits(title).lower()

    if not any(w in normalized for w in ("iphone", "آيفون", "ايفون")):
        return False

    if any(term in normalized for term in EXCLUDED_TERMS):
        return False

    return (
        re.search(
            r"(?:iphone|آيفون|ايفون)\s*(?:se|\d{1,2})\b",
            normalized,
            re.IGNORECASE,
        )
        is not None
    )


# ----------------------------
# Parsing
# ----------------------------

AVAILABILITY_PATTERNS = [
    r"(In Stock)",
    r"(Only \d+ left in stock - order soon\.)",
    r"(Usually ships within [^.]+)",
    r"(متوفر)",
    r"(متبقي \d+ فقط)",
]


def parse_product(card):
    """
    Parse one search-result card into a dict, or None if it isn't an iPhone
    (or can't be parsed). Does not set source / run_id / timestamps; the
    runner adds those.
    """
    try:
        asin = extract_asin(card)
        if not asin:
            return None

        title_element = card.select_one("h2 a span, h2 span.a-text-normal, h2 span")
        title = clean_text(
            title_element.get_text(" ", strip=True) if title_element else None
        )

        if not title or not is_iphone_title(title):
            return None

        # Only use the current price. A struck-through `.a-text-price` (list
        # price) must never be mistaken for what the product costs today.
        price_element = card.select_one(".a-price:not(.a-text-price) .a-offscreen")
        price = parse_number(
            price_element.get_text(" ", strip=True) if price_element else None
        )

        rating_element = card.select_one(
            "[aria-label*='out of 5 stars'], i.a-icon-star span.a-icon-alt"
        )
        rating_text = None
        if rating_element:
            rating_text = rating_element.get("aria-label") or rating_element.get_text(
                " ", strip=True
            )
        rating = parse_rating(rating_text)

        image_element = card.select_one("img.s-image, img[data-image-index]")
        image_url = None
        if image_element:
            image_url = (
                image_element.get("src")
                or image_element.get("data-src")
                or image_element.get("data-lazy-src")
            )

        # Canonical URL: the link's own path carries a changing ref= suffix.
        product_url = f"{BASE_URL}/dp/{asin}"

        card_text = clean_text(card.get_text(" ", strip=True)) or ""
        availability = None
        for pattern in AVAILABILITY_PATTERNS:
            match = re.search(pattern, card_text, re.IGNORECASE)
            if match:
                availability = clean_text(match.group(1))
                break

        return {
            "item_id": asin,
            "title": title,
            "price": price,
            "currency": "EGP" if price is not None else None,
            "availability": availability,
            "rating": rating,
            "url": product_url,
            "image_url": image_url,
        }

    except (AttributeError, TypeError, ValueError) as exc:
        print(f"Skipping a product that could not be parsed: {exc}")
        return None


def parse_page(html):
    """
    Parse one results page into (products, soup).

    A 200 response with no result cards at all means a layout change or a
    soft block. Treating that as "zero iPhones" would make every item look
    delisted, so it fails the run instead.
    """
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select('div[data-component-type="s-search-result"]')

    if not cards:
        raise ScrapeIncomplete(
            "page contained no search-result cards (layout change or soft block)"
        )

    products = [p for p in (parse_product(c) for c in cards) if p]
    return products, soup


# ----------------------------
# Pagination
# ----------------------------


def get_next_page(soup):
    next_link = soup.select_one("a.s-pagination-next:not(.s-pagination-disabled)")

    if not next_link or not next_link.get("href"):
        return None

    # Keep the query string: it carries the page number.
    return urljoin(BASE_URL, next_link["href"])


# ----------------------------
# Entry point used by scrapers.run
# ----------------------------


def scrape(max_pages=None):
    """Yield one dict per unique iPhone found across all result pages."""
    session = create_session()

    seen_items = set()
    seen_pages = set()
    url = SEARCH_URL
    page = 1

    print("Starting Amazon.eg iPhone scraper...")

    while url:
        if max_pages is not None and page > max_pages:
            print(f"Reached page limit: {max_pages}")
            break

        if url in seen_pages:
            print("Pagination loop detected. Stopping.")
            break
        seen_pages.add(url)

        print(f"Scraping page {page}...")
        html = fetch_page(session, url)
        products, soup = parse_page(html)
        print(f"Found {len(products)} relevant iPhones.")

        for product in products:
            if product["item_id"] in seen_items:
                continue
            seen_items.add(product["item_id"])
            yield product

        url = get_next_page(soup)
        if not url:
            print("No more pages.")
            break

        time.sleep(REQUEST_DELAY + random.uniform(0, 0.5))
        page += 1

    print(f"Total unique iPhones: {len(seen_items)}")
