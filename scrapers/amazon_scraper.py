import json
import random
import re
import time
from datetime import datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import urljoin, urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup


# ----------------------------
# Configuration
# ----------------------------

BASE_URL = "https://www.amazon.eg"
SEARCH_URL = "https://www.amazon.eg/s?k=iPhone"

REQUEST_DELAY = 2
REQUEST_TIMEOUT = 15

# Set this to an integer if you want a safety limit.
# Leave as None to follow pagination until Amazon has no next page.
MAX_PAGES = None

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/154.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.8",
}


# Words that usually indicate that the result is an accessory
# rather than an actual iPhone.
EXCLUDED_TERMS = [
    "case", "cover", "charger", "charging", "cable",
    "screen protector", "protector", "tempered glass",
    "replacement", "battery", "screen", "display",
    "adapter", "holder", "stand", "mount", "wallet",
    "bumper", "keyboard", "earbuds", "headphones", "airpods",
    "watch", "ipad", "macbook", "airtag",
    "جراب", "غطاء", "شاحن", "كابل", "واقي",
    "حماية", "بطارية", "شاشة", "محول", "حامل",
    "ايربودز", "سماعات", "ايباد", "ماك بوك",
]


# ----------------------------
# HTTP
# ----------------------------

def create_session():
    """Create one requests session for the whole scraping job."""
    session = requests.Session()
    session.headers.update(HEADERS)
    return session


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
    ]

    return any(term in text for term in challenge_terms)


def fetch_page(session, url):
    """Download one page and return its HTML."""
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
        print("Amazon returned a CAPTCHA/challenge page.")
        print("Stopping gracefully. No CAPTCHA bypass is attempted.")
        return None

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


def parse_reviews_count(text):
    """Extract a numeric review count from text such as '123 ratings'."""
    if not text:
        return None

    text = normalize_digits(text)

    # Keep digits only. This handles values such as:
    # "1,234 ratings"
    # "123 تقييم"
    digits = re.sub(r"[^\d]", "", text)

    return int(digits) if digits else None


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
    Decide whether a title represents an actual iPhone.

    The title must mention iPhone/آيفون/ايفون and an iPhone model.
    Accessory terms are explicitly rejected.
    """
    if not title:
        return False

    normalized = normalize_digits(title).lower()

    iphone_words = [
        "iphone",
        "آيفون",
        "ايفون",
    ]

    if not any(word in normalized for word in iphone_words):
        return False

    # Reject obvious accessories and unrelated Apple products.
    for term in EXCLUDED_TERMS:
        if term in normalized:
            return False

    # Require an identifiable iPhone model.
    #
    # Examples accepted:
    # iPhone 13
    # iPhone 15 Pro Max
    # iPhone 16e
    # آيفون 14
    #
    # SE is also accepted because it is a model name.
    model_pattern = re.search(
        r"(?:iphone|آيفون|ايفون)\s*(?:se|\d{1,2})\b",
        normalized,
        re.IGNORECASE,
    )

    return model_pattern is not None


# ----------------------------
# Product parsing
# ----------------------------

def parse_product(card, scraped_at):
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

        if not title or not is_iphone_title(title):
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

        price = parse_number(price_text)

        # Amazon uses .a-text-price for the crossed-out/list price.
        old_price_element = card.select_one(
            ".a-price.a-text-price .a-offscreen, "
            ".a-text-price .a-offscreen"
        )

        old_price_text = (
            old_price_element.get_text(" ", strip=True)
            if old_price_element
            else None
        )

        old_price = parse_number(old_price_text)

        # Never infer an old price. Calculate the discount only
        # when both values genuinely exist.
        discount_percentage = None

        if (
            price is not None
            and old_price is not None
            and old_price > 0
            and old_price > price
        ):
            discount_percentage = round(
                ((old_price - price) / old_price) * 100,
                2,
            )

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

        rating = parse_rating(rating_text)

        # Review counts are often exposed as aria-label:
        # "123 ratings"
        reviews_element = card.select_one(
            "[aria-label*='ratings'], "
            "[aria-label*='rating']"
        )

        reviews_text = (
            reviews_element.get("aria-label")
            if reviews_element
            else None
        )

        reviews_count = parse_reviews_count(reviews_text)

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
        currency = "EGP" if price is not None else None

        return {
            "title": title,
            "price": price,
            "currency": currency,
            "url": product_url,
            "source": "amazon.eg",
            "scraped_at": scraped_at,
            "availability": availability,
            "rating": rating,
            "reviews_count": reviews_count,
            "image_url": image_url,
            "old_price": old_price,
            "discount_percentage": discount_percentage,
        }

    except Exception as exc:
        # A malformed product should not stop the entire scrape.
        print(f"Skipping product because it could not be parsed: {exc}")
        return None


def parse_products(html, scraped_at):
    """Parse all Amazon product cards from one search-results page."""
    soup = BeautifulSoup(html, "html.parser")

    # This is Amazon's main search-result container.
    cards = soup.select(
        'div[data-component-type="s-search-result"]'
    )

    products = []

    for card in cards:
        product = parse_product(card, scraped_at)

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

    return normalize_url(href)


# ----------------------------
# Scraping
# ----------------------------

def scrape_amazon():
    """Scrape all relevant iPhones from Amazon search pagination."""
    session = create_session()

    products = []
    seen_ids = set()
    seen_pages = set()

    current_url = SEARCH_URL
    page_number = 1

    print("Starting Amazon.eg iPhone scraper...")
    print()

    while current_url:
        if MAX_PAGES is not None and page_number > MAX_PAGES:
            print(f"Reached configured page limit: {MAX_PAGES}")
            break

        if current_url in seen_pages:
            print("Pagination loop detected. Stopping.")
            break

        seen_pages.add(current_url)

        print(f"Scraping page {page_number}...")

        html = fetch_page(session, current_url)

        if html is None:
            print("Could not retrieve the page. Stopping.")
            break

        scraped_at = datetime.now().astimezone().isoformat()

        page_products, soup = parse_products(
            html,
            scraped_at,
        )

        print(f"Found {len(page_products)} relevant iPhones.")

        for product in page_products:
            # The ASIN is not included in the output schema,
            # so use the /dp/ASIN part of the URL as the primary
            # deduplication key.
            match = re.search(
                r"/dp/([A-Z0-9]{10})",
                product["url"],
            )

            if match:
                product_id = match.group(1)
            else:
                product_id = product["url"]

            if product_id in seen_ids:
                continue

            seen_ids.add(product_id)
            products.append(product)

        next_url = get_next_page(soup)

        if not next_url:
            print("No more pages.")
            break

        # Small delay between requests.
        delay = REQUEST_DELAY + random.uniform(0, 0.5)
        time.sleep(delay)

        current_url = next_url
        page_number += 1

    print()
    print(f"Total unique iPhones: {len(products)}")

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
