import re
from datetime import datetime, timezone

from bs4 import BeautifulSoup
import undetected_chromedriver as uc

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def extract_single_product(product) -> dict:
    scraped_time = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    # 1. Title
    name_elem = product.find(
        "h2",
        {"data-qa": "plp-product-box-name"}
    )
    product_name = name_elem.text.strip() if name_elem else None

    # 2. Price (resilient matching against dynamic CSS class hashing)
    price_elem = product.find("strong", class_=re.compile(r"amount", re.I))
    if not price_elem:
        price_elem = product.find(class_=re.compile(r"amount", re.I))
    if not price_elem:
        for s in product.find_all("strong"):
            if re.search(r"\d", s.get_text()):
                price_elem = s
                break

    raw_price = price_elem.text.strip() if price_elem else None

    product_price = None
    if raw_price:
        clean_num = re.sub(r"[^\d.]", "", raw_price.replace(",", ""))
        try:
            product_price = float(clean_num) if clean_num else None
        except (ValueError, TypeError):
            product_price = None

    # 3. Currency
    curr_elem = product.find("span", class_=re.compile(r"currency", re.I))
    if not curr_elem:
        curr_elem = product.find(class_=re.compile(r"currency", re.I))
    currency = curr_elem.text.strip() if curr_elem else "EGP"

    # 4. Product URL
    product_url = None

    link_elem = product.find(
        "a",
        class_=re.compile(r"_productBoxLink")
    )

    if link_elem and link_elem.get("href"):
        href = link_elem["href"]

        if href.startswith("http"):
            product_url = href
        else:
            product_url = "https://www.noon.com" + (
                href if href.startswith("/") else f"/{href}"
            )

    # Availability
    stock_text = "Unknown"

    # 5. Rating (resilient matching against dynamic CSS class hashing)
    rate_elem = product.find(class_=re.compile(r"textCtr|rating|star", re.I))
    raw_rate = rate_elem.text.strip() if rate_elem else None

    product_rate = None
    if raw_rate:
        match = re.search(r"\d+(?:\.\d+)?", raw_rate)
        if match:
            try:
                val = float(match.group(0))
                if 0 <= val <= 5:
                    product_rate = val
            except (ValueError, TypeError):
                product_rate = None

    # 6. Image URL
    img_elem = product.find("img")
    image_url = None

    if img_elem:
        candidates = [
            img_elem.get("data-src"),
            img_elem.get("src"),
            img_elem.get("data-lazy-src"),
        ]
        for c in candidates:
            if c and "placeholder" not in c:
                image_url = c
                break
        if not image_url and img_elem.get("src"):
            image_url = img_elem.get("src")

        if image_url and image_url.startswith("//"):
            image_url = "https:" + image_url

    return {
        "title": product_name,
        "price": product_price,
        "currency": currency,
        "url": product_url,
        "source": "noon",
        "scraped_at": scraped_time,
        "availability": stock_text,
        "rating": product_rate,
        "image_url": image_url,
    }


def run_noon_scraper() -> list:
    print("[NOON] Starting Noon iPhone scraper...")

    options = uc.ChromeOptions()
    options.add_argument("--lang=en-US")

    options.add_experimental_option(
        "prefs",
        {
            "profile.default_content_setting_values.notifications": 2,
            "profile.managed_default_content_settings.popups": 2,
        },
    )

    driver = None
    all_products = []

    try:
        driver = uc.Chrome(
            options=options,
            version_main=157
        )

        url = (
            "https://www.noon.com/egypt-en/"
            "electronics-and-mobiles/mobiles-and-accessories/"
            "mobiles-20905/apple/"
        )

        driver.get(url)

        WebDriverWait(driver, 15).until(
            EC.presence_of_all_elements_located(
                (By.XPATH, "//div[@data-qa='plp-product-box']")
            )
        )

        soup = BeautifulSoup(
            driver.page_source,
            "html.parser"
        )

        products_elements = soup.find_all(
            "div",
            {"data-qa": "plp-product-box"}
        )

        print(
            f"[NOON] Found {len(products_elements)} products on page."
        )

        for product_element in products_elements:
            product_data = extract_single_product(product_element)
            all_products.append(product_data)

    except Exception as e:
        print(f"[NOON ERROR] Failed during scraping: {e}")

    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception as e:
                print(
                    f"[NOON WARNING] Browser cleanup issue: {e}")
            finally:
                try:
                    uc.Chrome.__del__ = lambda self: None
                except Exception:
                    pass
                driver = None

    return all_products


if __name__ == "__main__":
    data = run_noon_scraper()
    print(f"Total scraped from Noon: {len(data)}")
