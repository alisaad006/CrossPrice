import re
import time
from datetime import datetime, timezone
from bs4 import BeautifulSoup
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC



def extract_single_product(product) -> dict:
    scraped_time = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # 1. Title
    name_elem = product.find("h2", {"data-qa": "plp-product-box-name"})
    product_name = name_elem.text.strip() if name_elem else None

    # 2. Price
    price_elem = product.find("strong", {"class": "_amount_layq2_58"})
    raw_price = price_elem.text.strip() if price_elem else None

    try:
        product_price = float(raw_price.replace(",", "")) if raw_price else None
    except (ValueError, AttributeError):
        product_price = None

    # 3. Currency
    curr_elem = product.find("span", {"class": "_currency_layq2_30"})
    currency = curr_elem.text.strip() if curr_elem else "EGP"

    # 4. Product URL
    product_url = None
    link_elem = product.find("a", class_=re.compile(r"_productBoxLink"))

    if link_elem and link_elem.get("href"):
        href = link_elem["href"]
        if href.startswith("http"):
            product_url = href
        else:
            product_url = "https://www.noon.com" + (
                href if href.startswith("/") else f"/{href}"
            )

    # Availability: fixed value because individual product pages
    # are intentionally not opened during scraping.
    stock_text = "Available"

    # 5. Rating
    rate_elem = product.find("div", {"class": "_textCtr_1r83y_16"})
    raw_rate = rate_elem.text.strip() if rate_elem else None

    try:
        product_rate = float(raw_rate) if raw_rate else None
    except (ValueError, AttributeError):
        product_rate = None

    # 6. Image URL
    img_elem = product.find("img")
    image_url = None

    if img_elem:
        image_url = img_elem.get("data-src") or img_elem.get("src")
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
    
    driver = uc.Chrome(options=options)
    all_products = []

    try:
        url = "https://www.noon.com/egypt-en/electronics-and-mobiles/mobiles-and-accessories/mobiles-20905/apple/"
        driver.get(url)
        
        WebDriverWait(driver, 15).until(
            EC.presence_of_all_elements_located((By.XPATH, "//div[@data-qa='plp-product-box']"))
        )
        
        soup = BeautifulSoup(driver.page_source, "html.parser")
        products_elements = soup.find_all("div", {"data-qa": "plp-product-box"})
        
        print(f"[NOON] Found {len(products_elements)} products on page.")

        for p_elem in products_elements:
            product_data = extract_single_product(p_elem)
            all_products.append(product_data)

    except Exception as e:
        print(f"[NOON ERROR] Failed during scraping: {e}")
    finally:
        driver.quit()

    return all_products


if __name__ == "__main__":
    data = run_noon_scraper()
    print(f"Total scraped from Noon: {len(data)}")