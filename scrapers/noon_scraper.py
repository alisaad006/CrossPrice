import os
from pathlib import Path
import random
import re
import time
from datetime import datetime, timezone

from bs4 import BeautifulSoup
from dotenv import load_dotenv

load_dotenv()

BASE_URL = "https://www.noon.com"
# What to scrape (URL + category) now lives in config/scrape_targets.py.
DEFAULT_LISTING_URL = (
    "https://www.noon.com/egypt-en/electronics-and-mobiles/mobiles-and-accessories/mobiles-20905/apple/"
)
# Optional override of the per-target max_pages, handy for quick tests (NOON_MAX_PAGES=1).
MAX_PAGES_OVERRIDE = os.getenv("NOON_MAX_PAGES")
FETCH_DETAILS = os.getenv("NOON_FETCH_DETAILS", "false").lower() == "true"
HEADLESS = os.getenv("NOON_HEADLESS", "false").lower() == "true"
PAGE_TIMEOUT = 15
PAGE_DELAY = (1.5, 3.0)       # seconds between listing pages
DETAIL_DELAY = (0.8, 1.6)     # seconds between product pages (only if FETCH_DETAILS)

PRODUCT_BOX = {"data-qa": "plp-product-box"}
STOCK_WORDS = ("left", "stock", "only", "units", "sold out", "متبقي", "نفذ")
SKU_RE = re.compile(r"/([A-Za-z0-9]+)/p(?:/|\?|$)")


# ----------------------------
# Parsing (pure functions - no browser needed, easy to unit test)
# ----------------------------

def _text(elem):
    return " ".join(elem.get_text(" ", strip=True).split()) if elem else None


def _find_stock_text(soup_or_card):
    for nudge in soup_or_card.find_all(class_=re.compile(r"nudge", re.I)):
        text = _text(nudge)
        if text and any(word in text.lower() for word in STOCK_WORDS):
            return text
    return None


PRODUCT_IMAGE_RE = re.compile(r"nooncdn\.com/p/", re.I)


def noon_product_image(card):
    """First real product photo in a Noon card (f.nooncdn.com/p/...), or None."""
    for img in card.find_all(["img", "source"]):
        for attr in ("src", "data-src", "srcset", "data-srcset"):
            value = (img.get(attr) or "").strip()
            if not value:
                continue
            url = value.split(",")[0].split()[0]   # srcset: "url 1x, url 2x"
            if url.startswith("//"):
                url = "https:" + url
            if url.startswith("http") and PRODUCT_IMAGE_RE.search(url):
                return url
    return None


def parse_product_card(card, scraped_at: str, category: str = "mobiles") -> dict:
    # Title
    name_elem = (card.find(attrs={"data-qa": "plp-product-box-name"})
                 or card.find(attrs={"data-qa": re.compile(r"product.*name", re.I)}))
    title = _text(name_elem)

    # Price (raw text - cleaned later in Silver)
    price_elem = (card.find("strong", class_=re.compile(r"amount", re.I))
                  or card.find(class_=re.compile(r"(^|_)amount", re.I)))
    price = _text(price_elem)

    # Currency
    curr_elem = card.find(class_=re.compile(r"currency", re.I))
    currency = _text(curr_elem) or "EGP"

    # URL
    link_elem = (card.find("a", class_=re.compile(r"productBoxLink", re.I))
                 or card.find("a", href=re.compile(r"/p(/|\?|$)")))
    url = None
    if link_elem and link_elem.get("href"):
        href = link_elem["href"]
        url = href if href.startswith("http") else BASE_URL + href
        url = url.split("?")[0]

    sku_match = SKU_RE.search(url or "")

    # Rating (raw text)
    rate_elem = card.find(class_=re.compile(r"textCtr|rating", re.I))
    rating = _text(rate_elem)

    # Image: the card is a carousel that mixes product photos with "media-placeholder.svg"
    # and icons (wishlist, nudges, express), so the first <img> is often not the phone.
    image_url = noon_product_image(card)

    return {
        "title": title,
        "price": price,
        "currency": currency,
        "url": url,
        "source": "noon",
        "category": category,
        "source_product_id": sku_match.group(1) if sku_match else None,
        "scraped_at": scraped_at,
        "availability": _find_stock_text(card),   # None = listing didn't say
        "rating": rating,
        "image_url": image_url,
    }


def parse_listing(html: str, scraped_at: str, category: str = "mobiles") -> list:
    soup = BeautifulSoup(html, "html.parser")
    return [parse_product_card(card, scraped_at, category) for card in soup.find_all("div", PRODUCT_BOX)]


def page_url(page: int, listing_url: str = DEFAULT_LISTING_URL) -> str:
    base = listing_url.split("?")[0]
    return base if page == 1 else f"{base}?page={page}"


# ----------------------------
# Browser
# ----------------------------

def installed_chrome_major_version():
    """Major version of the installed Chrome (e.g. 157), or None if it can't be found.

    undetected-chromedriver downloads the NEWEST driver by default; when Chrome on
    the PC hasn't updated yet the two don't match and Chrome refuses to start.
    Override with CHROME_VERSION_MAIN in .env if detection fails.
    """
    forced = os.getenv("CHROME_VERSION_MAIN")
    if forced and forced.strip().isdigit():
        return int(forced)
    version = None
    try:
        if os.name == "nt":
            import winreg
            for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
                try:
                    with winreg.OpenKey(hive, r"Software\Google\Chrome\BLBeacon") as key:
                        version = winreg.QueryValueEx(key, "version")[0]
                        break
                except OSError:
                    continue
        else:
            import subprocess
            for exe in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
                try:
                    version = subprocess.run([exe, "--version"], capture_output=True, text=True,
                                             timeout=10).stdout
                    if version:
                        break
                except (OSError, subprocess.SubprocessError):
                    continue
    except Exception:
        return None
    match = re.search(r"(\d+)\.", version or "")
    return int(match.group(1)) if match else None


def build_driver():
    import undetected_chromedriver as uc

    options = uc.ChromeOptions()
    options.add_argument("--lang=en-US")
    options.page_load_strategy = "eager"   # don't wait for ads/trackers
    if os.getenv("CHROME_NO_SANDBOX", "false").lower() == "true":
        # Inside Docker (Airflow): Chrome's sandbox can't start and /dev/shm is small.
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--window-size=1366,900")
    options.add_experimental_option(
        "prefs",
        {
            "profile.default_content_setting_values.notifications": 2,
            "profile.managed_default_content_settings.popups": 2,
            "profile.managed_default_content_settings.images": 2,  # don't download images
        },
    )
    chrome_major = installed_chrome_major_version()
    if chrome_major:
        print(f"[NOON] Chrome {chrome_major} found - using the matching ChromeDriver")
    # version_main=None lets undetected-chromedriver pick the newest driver (old behaviour)
    driver = uc.Chrome(options=options, headless=HEADLESS, version_main=chrome_major)
    driver.set_page_load_timeout(45)
    return driver


def _save_debug_page(driver, page: int) -> None:
    """Keep the HTML Noon returned when no products appeared (debug/noon/, ignored by git)."""
    try:
        folder = Path(__file__).resolve().parent.parent / "debug" / "noon"
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{datetime.now().strftime('%H%M%S')}_p{page}.html"
        path.write_text(driver.page_source, encoding="utf-8")
        print(f"[NOON] Saved the page to {path}")
    except Exception as exc:
        print(f"[NOON WARN] could not save debug page: {exc}")


def _scroll_to_bottom(driver, steps: int = 6, pause: float = 0.35):
    """Scroll in steps so lazy-loaded cards/images get their real attributes."""
    for i in range(1, steps + 1):
        driver.execute_script(f"window.scrollTo(0, document.body.scrollHeight * {i / steps});")
        time.sleep(pause)


def _fetch_stock_from_product_page(driver, url: str):
    try:
        driver.get(url)
        return _find_stock_text(BeautifulSoup(driver.page_source, "html.parser"))
    except Exception as exc:
        print(f"[NOON WARN] could not open product page {url}: {exc}")
        return None


def target_urls(target: dict) -> list:
    """[(url, max_pages), ...] from a target with "urls" (or an older single "url")."""
    urls = target.get("urls") or [target["url"]]
    return [(u if isinstance(u, (tuple, list)) else (u, target.get("max_pages", 10))) for u in urls]


def run_noon_target(target: dict) -> list:
    """All listing pages of one target (e.g. every phone brand) with ONE browser; de-duplicated by SKU."""
    category = target["category"]
    started = time.time()
    driver = build_driver()
    products, seen, per_url = [], set(), []
    try:
        for i, (url, pages) in enumerate(target_urls(target)):
            if i:
                time.sleep(random.uniform(3, 6))
            found = run_noon_scraper(url, category, pages, driver=driver, seen=seen)
            products.extend(found)
            per_url.append((url.rstrip("/").rsplit("/", 1)[-1], len(found)))
    finally:
        driver.quit()
    print(f"[NOON] {category}: " + ", ".join(f"{name} {n}" for name, n in per_url)
          + f"  -> {len(products)} products in {time.time() - started:.0f}s")
    return products


def run_noon_scraper(listing_url: str = DEFAULT_LISTING_URL, category: str = "mobiles",
                     max_pages: int = 10, driver=None, seen=None) -> list:
    """Scrape one listing across its pages. Pass `driver` (and `seen`) to reuse one browser for several listings."""
    from selenium.common.exceptions import TimeoutException
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    if MAX_PAGES_OVERRIDE:
        max_pages = int(MAX_PAGES_OVERRIDE)
    print(f"[NOON] Starting: {listing_url} category={category}, max_pages={max_pages}, "
          f"details={FETCH_DETAILS}, headless={HEADLESS}")
    started = time.time()
    own_driver = driver is None
    driver = driver or build_driver()
    products = []
    seen = set() if seen is None else seen

    try:
        for page in range(1, max_pages + 1):
            url = page_url(page, listing_url)
            try:
                driver.get(url)
                WebDriverWait(driver, PAGE_TIMEOUT).until(
                    EC.presence_of_all_elements_located((By.XPATH, "//div[@data-qa='plp-product-box']"))
                )
            except TimeoutException:
                print(f"[NOON] No products on page {page} - stopping. Page title: {driver.title!r}")
                _save_debug_page(driver, page)
                break

            _scroll_to_bottom(driver)
            scraped_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
            page_products = parse_listing(driver.page_source, scraped_at, category)

            new = [p for p in page_products if (p["source_product_id"] or p["url"]) not in seen]
            for p in new:
                seen.add(p["source_product_id"] or p["url"])
            products.extend(new)
            print(f"[NOON] Page {page}: {len(page_products)} cards, {len(new)} new")

            if not new:   # Noon repeats the last page when you go past the end
                break
            time.sleep(random.uniform(*PAGE_DELAY))

        if FETCH_DETAILS:
            for p in products:
                if p["url"] and p["availability"] is None:
                    p["availability"] = _fetch_stock_from_product_page(driver, p["url"])
                    time.sleep(random.uniform(*DETAIL_DELAY))

    except Exception as exc:
        print(f"[NOON ERROR] Failed during scraping: {exc}")
    finally:
        if own_driver:
            driver.quit()

    print(f"[NOON] Done: {len(products)} products in {time.time() - started:.0f}s")
    return products


if __name__ == "__main__":
    data = run_noon_scraper()
    print(f"Total scraped from Noon: {len(data)}")
