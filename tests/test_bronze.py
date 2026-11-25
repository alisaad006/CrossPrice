"""Unit tests for the Bronze layer - no MinIO, no browser, no internet needed.

    pytest tests/
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))

from ingestion.upload_to_minio import EmptyScrapeError, bronze_partition_date, upload_to_bronze
from config.scrape_targets import AMAZON_TARGETS, NOON_TARGETS
from scrapers.amazon_scraper import build_search_url, get_next_page, is_relevant_title
from scrapers.noon_scraper import page_url, parse_listing


class FakeMinio:
    def __init__(self):
        self.buckets, self.objects = set(), {}

    def bucket_exists(self, name):
        return name in self.buckets

    def make_bucket(self, name):
        self.buckets.add(name)

    def put_object(self, bucket, name, stream, length, content_type, metadata=None):
        self.objects[(bucket, name)] = {"body": stream.read(), "metadata": metadata}


SAMPLE = [{"title": "iPhone 17 Pro 256GB", "price": "EGP 90,715.00", "source": "amazon"}]


# ---------------- upload_to_bronze ----------------

def test_1am_cairo_run_goes_to_cairo_date_not_utc():
    run = datetime(2026, 11, 16, 23, 0, tzinfo=timezone.utc)   # = 01:00 on the 17th in Cairo
    assert bronze_partition_date(run) == "2026-11-17"


def test_same_day_runs_do_not_overwrite_each_other():
    client = FakeMinio()
    run = datetime(2026, 11, 17, 8, 0, tzinfo=timezone.utc)
    first = upload_to_bronze(SAMPLE, "amazon", client, "lake", run_ts=run)
    second = upload_to_bronze(SAMPLE, "amazon", client, "lake", run_ts=run)
    assert first != second
    assert len(client.objects) == 2
    assert first.startswith("bronze/amazon/mobiles/dt=2026-11-17/products_")


def test_category_goes_into_path_and_metadata():
    client = FakeMinio()
    name = upload_to_bronze(SAMPLE, "noon", client, "lake", category="laptops")
    assert name.startswith("bronze/noon/laptops/dt=")
    assert client.objects[("lake", name)]["metadata"]["category"] == "laptops"


@pytest.mark.parametrize("bad", ["Mobiles", "mobile phones", "", "../x"])
def test_bad_category_rejected(bad):
    with pytest.raises(ValueError):
        upload_to_bronze(SAMPLE, "noon", FakeMinio(), "lake", category=bad)


def test_upload_keeps_data_and_metadata():
    client = FakeMinio()
    name = upload_to_bronze(SAMPLE, "amazon", client, "lake")
    stored = client.objects[("lake", name)]
    assert json.loads(stored["body"]) == SAMPLE
    assert stored["metadata"]["record-count"] == "1"
    assert "lake" in client.buckets


def test_empty_scrape_is_never_uploaded():
    client = FakeMinio()
    with pytest.raises(EmptyScrapeError):
        upload_to_bronze([], "noon", client, "lake")
    assert client.objects == {}


def test_unknown_source_rejected():
    with pytest.raises(ValueError):
        upload_to_bronze(SAMPLE, "jumia", FakeMinio(), "lake")


# ---------------- noon parsing ----------------

NOON_HTML = """
<div data-qa="plp-product-box">
  <a class="_productBoxLink_ab12" href="/egypt-en/iphone-17-pro-256gb-silver/N70106183V/p/?o=xyz">
    <img src="//f.nooncdn.com/p/n1.jpg">
    <h2 data-qa="plp-product-box-name">Apple iPhone 17 Pro 256GB Silver</h2>
  </a>
  <span class="_currency_zz99_30">EGP</span><strong class="_amount_zz99_58">90,715</strong>
  <div class="_textCtr_9k_16">4.7</div>
  <div class="_nudgeText_x1">Only 2 left in stock</div>
</div>
<div data-qa="plp-product-box">
  <a class="_productBoxLink_ab12" href="/egypt-en/iphone-16-128gb-black/N60000001A/p/">
    <img src="data:image/gif;base64,AAA" data-src="https://f.nooncdn.com/p/n2.jpg">
    <h2 data-qa="plp-product-box-name">Apple iPhone 16 128GB Black</h2>
  </a>
  <strong class="_amount_zz99_58">45,999</strong>
</div>
"""


def test_noon_listing_parsed_with_new_class_hashes():
    rows = parse_listing(NOON_HTML, "2026-11-17T08:00:00+00:00", "mobiles")
    assert len(rows) == 2
    first, second = rows

    assert first["title"] == "Apple iPhone 17 Pro 256GB Silver"
    assert first["price"] == "90,715"                 # raw text in Bronze
    assert first["currency"] == "EGP"
    assert first["url"] == "https://www.noon.com/egypt-en/iphone-17-pro-256gb-silver/N70106183V/p/"
    assert first["source_product_id"] == "N70106183V"
    assert first["category"] == "mobiles"
    assert first["rating"] == "4.7"
    assert first["availability"] == "Only 2 left in stock"
    assert first["image_url"] == "https://f.nooncdn.com/p/n1.jpg"
    assert first["scraped_at"].endswith("+00:00")

    assert second["availability"] is None             # unknown, not a fake "Available"
    assert second["rating"] is None
    assert second["image_url"] == "https://f.nooncdn.com/p/n2.jpg"


def test_noon_page_url():
    assert "?page=" not in page_url(1)
    assert page_url(3).endswith("/apple/?page=3")
    assert page_url(2, "https://www.noon.com/egypt-en/laptops/?sort=x") == \
        "https://www.noon.com/egypt-en/laptops/?page=2"


# ---------------- config / amazon ----------------

def test_scrape_targets_are_valid():
    for t in AMAZON_TARGETS:
        assert t["category"] and (t.get("search_terms") or t.get("search_term"))
    from scrapers.noon_scraper import target_urls
    for t in NOON_TARGETS:
        assert t["category"] and target_urls(t)
        for url, pages in target_urls(t):
            assert url.startswith("https://www.noon.com/") and pages >= 1
    # same categories on both sides, so they can be matched later
    assert {t["category"] for t in AMAZON_TARGETS} == {t["category"] for t in NOON_TARGETS}


def test_amazon_search_url_and_filter():
    assert build_search_url("iPhone") == "https://www.amazon.eg/s?k=iPhone"
    assert build_search_url("gaming laptop") == "https://www.amazon.eg/s?k=gaming+laptop"
    assert is_relevant_title("Apple iPhone 16 128GB", only_iphones=True)
    assert not is_relevant_title("iPhone 16 Silicone Case", only_iphones=True)
    assert is_relevant_title("Lenovo IdeaPad Slim 3", only_iphones=False)


@pytest.mark.parametrize("title", [
    "Apple iPhone 16e 128GB White",
    "iPhone 16 Pro Max 256GB 6.9-inch Super Retina XDR display",   # "display" + storage = phone
    "Apple iPhone Air (256 GB) - Sky Blue",
    "Apple iPhone 13, 128GB, Midnight (Renewed) Battery Health 90%",
    "Apple iPhone 17 Pro (256 GB) - Cosmic Orange Standard Edition",  # "stand" inside a word
    "Apple iPhone XR 64GB",
    "iPhone Duo 256GB Star White",
    "موبايل ابل ايفون 15 برو 256 جيجا",
])
def test_amazon_filter_keeps_real_phones(title):
    assert is_relevant_title(title, only_iphones=True)


@pytest.mark.parametrize("title", [
    "Spigen Ultra Hybrid case for iPhone 15",
    "iPhone 13 replacement screen",
    "iPhone 16 battery",
    "Tempered Glass Screen Protector iPhone 16 Pro",
    "Car mount holder compatible with iPhone 14",
    "iPhone 16 Pro Max LCD display replacement",
    "جراب ايفون 15",
])
def test_amazon_filter_drops_accessories(title):
    assert not is_relevant_title(title, only_iphones=True)


def test_amazon_search_terms_are_merged_and_deduplicated(monkeypatch):
    import scripts.run_amazon_ingestion as runner

    results = {
        "iPhone": [{"source_product_id": "A1"}, {"source_product_id": "A2"}],
        "iPhone 16": [{"source_product_id": "A2"}, {"source_product_id": "A3"}],
    }
    monkeypatch.setattr(runner, "scrape_amazon", lambda search_term, **kw: results[search_term])
    monkeypatch.setattr(runner, "pause_between_terms", lambda: None)
    monkeypatch.setattr(runner, "create_session", lambda: None)

    merged = runner.scrape_target({"category": "mobiles", "search_terms": ["iPhone", "iPhone 16"]})
    assert [p["source_product_id"] for p in merged] == ["A1", "A2", "A3"]


def test_amazon_stops_when_blocked(monkeypatch):
    import scripts.run_amazon_ingestion as runner

    called = []
    monkeypatch.setattr(runner, "scrape_amazon", lambda search_term, **kw: called.append(search_term) or [])
    monkeypatch.setattr(runner, "pause_between_terms", lambda: None)
    monkeypatch.setattr(runner, "create_session", lambda: None)

    runner.scrape_target({"category": "mobiles", "search_terms": ["a", "b", "c", "d"]})
    assert called == ["a", "b"]   # two empty searches in a row -> stop


def test_amazon_next_page_keeps_the_search():
    from bs4 import BeautifulSoup
    soup = BeautifulSoup('<a class="s-pagination-next" href="/s?k=iPhone&amp;page=2&amp;qid=1">Next</a>', "html.parser")
    assert get_next_page(soup) == "https://www.amazon.eg/s?k=iPhone&page=2&qid=1"


def test_amazon_bot_check_page_stops_the_run(monkeypatch):
    import scripts.run_amazon_ingestion as runner
    from scrapers.amazon_scraper import AmazonBlocked, is_challenge_page

    akamai = ('<meta http-equiv="refresh" content="5; URL=\'/s?k=iPhone&bm-verify=AAQ\'" />'
              '<script>xhr.open("POST", "/_sec/verify?provider=interstitial", false);</script>')
    assert is_challenge_page(akamai)

    called = []

    def fake(search_term, **kw):
        called.append(search_term)
        if search_term == "b":
            raise AmazonBlocked("x")
        return [{"source_product_id": search_term}]

    monkeypatch.setattr(runner, "scrape_amazon", fake)
    monkeypatch.setattr(runner, "pause_between_terms", lambda: None)
    monkeypatch.setattr(runner, "create_session", lambda: None)

    merged = runner.scrape_target({"category": "mobiles", "search_terms": ["a", "b", "c"]})
    assert called == ["a", "b"]                       # stopped right after the bot check
    assert [p["source_product_id"] for p in merged] == ["a"]   # keeps what it had


# ---------------- v3.4.0: phones of 9 brands ----------------
from scrapers.amazon_scraper import is_phone_title, title_brand  # noqa: E402

BRANDS = ["Apple", "Samsung", "Oppo", "Huawei", "Xiaomi", "Realme", "Honor", "Vivo", "Infinix"]


@pytest.mark.parametrize("title,brand", [
    ("Samsung Galaxy A56 5G Dual SIM Smartphone, 8GB RAM, 256GB Storage, Awesome Graphite", "Samsung"),
    ("Samsung Galaxy S25 Ultra AI Phone, 12GB RAM, 512GB, Titanium Silverblue, 6.9-inch display, S Pen", "Samsung"),
    ("Samsung Galaxy Z Fold7 12GB 512GB", "Samsung"),
    ("هاتف سامسونج جالاكسي A56 ذاكرة 256 جيجا رام 8 جيجا", "Samsung"),
    ("Xiaomi Redmi Note 14 Pro 5G 12GB+512GB Midnight Black", "Xiaomi"),
    ("POCO X7 Pro 5G 12GB 512GB", "Xiaomi"),
    ("HUAWEI nova 13i Smartphone, 8GB+256GB, Black", "Huawei"),
    ("OPPO Reno14 F 5G 12GB 256GB Luminous Green", "Oppo"),
    ("Infinix HOT 60 Pro+ 8GB RAM 256GB", "Infinix"),
    ("Honor X9c 5G 12GB 256GB Titanium Black", "Honor"),
    ("realme C75 8GB 256GB", "Realme"),
    ("vivo Y29 8GB RAM 256GB", "Vivo"),
    ("Samsung Galaxy A16 5000mAh battery 128GB Black", "Samsung"),
    ("Apple iPhone 16 128GB", "Apple"),
])
def test_phone_filter_keeps_phones_of_every_brand(title, brand):
    assert title_brand(title) == brand
    assert is_relevant_title(title, brands=BRANDS)


@pytest.mark.parametrize("title", [
    "Spigen Ultra Hybrid case for Galaxy S25 Ultra",
    "Samsung Galaxy Tab S10 FE 8GB 128GB", "Xiaomi Pad 7 8GB 256GB", "HONOR Pad 9 8GB 256GB",
    "Samsung EVO Plus microSD 256GB", "Samsung 980 PRO SSD 1TB", "Samsung Galaxy Book4 16GB 512GB SSD",
    "Samsung Galaxy Watch8 Classic 32GB", "HUAWEI WATCH GT 5 46mm", "Xiaomi Redmi Buds 6 Active",
    "Samsung Galaxy A16 LCD screen replacement 128GB", "Tempered glass screen protector for Redmi Note 14",
    "Samsung 25W Charger for Galaxy", "جراب لسامسونج جالاكسي A55",
    "Lenovo Legion 5 16GB 1TB",                       # not one of the brands
    "iPhone 16 Silicone Case",
])
def test_phone_filter_drops_everything_else(title):
    assert not is_relevant_title(title, brands=BRANDS)


def test_phone_filter_only_asked_brands():
    assert not is_phone_title("Samsung Galaxy A56 8GB 256GB", brands=["Apple"])


def test_amazon_term_can_have_its_own_page_limit():
    import scripts.run_amazon_ingestion as runner
    assert runner.search_terms({"search_terms": ["iPhone", ("Samsung Galaxy A", 3)], "max_pages": 2}) == \
        [("iPhone", 2), ("Samsung Galaxy A", 3)]


def test_noon_reads_every_url_of_a_target_with_one_browser(monkeypatch):
    import scrapers.noon_scraper as noon
    calls, quits = [], []

    class FakeDriver:
        def quit(self): quits.append(1)

    monkeypatch.setattr(noon, "build_driver", lambda: FakeDriver())
    monkeypatch.setattr(noon.time, "sleep", lambda s: None)

    def fake(url, category, pages, driver=None, seen=None):
        calls.append((url, pages, isinstance(driver, FakeDriver)))
        new = [{"source_product_id": url[-2]}] if url[-2] not in seen else []
        seen.update(p["source_product_id"] for p in new)
        return new

    monkeypatch.setattr(noon, "run_noon_scraper", fake)
    out = noon.run_noon_target({"category": "mobiles", "urls": [("https://x/a/", 3), "https://x/b/"], "max_pages": 5})
    assert calls == [("https://x/a/", 3, True), ("https://x/b/", 5, True)]
    assert len(out) == 2 and quits == [1]


def test_results_that_are_all_accessories_do_not_count_as_blocked(monkeypatch):
    import scripts.run_amazon_ingestion as runner
    called = []

    def fake(search_term, **kw):
        called.append(search_term)
        runner.scrape_amazon.last_result_cards = 50        # Amazon showed 50 results, all cases
        return []

    fake.last_result_cards = 50
    monkeypatch.setattr(runner, "scrape_amazon", fake)
    monkeypatch.setattr(runner, "pause_between_terms", lambda: None)
    monkeypatch.setattr(runner, "create_session", lambda: None)
    runner.scrape_target({"category": "mobiles", "search_terms": ["a", "b", "c", "d"]})
    assert called == ["a", "b", "c", "d"]                  # kept going


def test_skip_terms_for_quick_tests(monkeypatch):
    import scripts.run_amazon_ingestion as runner
    monkeypatch.setenv("AMAZON_SKIP_TERMS", "iPhone")
    assert runner.search_terms({"search_terms": ["iPhone 17", ("Vivo 256GB RAM", 2)], "max_pages": 2}) == [("Vivo 256GB RAM", 2)]


def test_amazon_card_with_a_brand_heading_keeps_the_real_title():
    """Probe 25 Nov: some cards have a brand-only heading ("Samsung") above the real title."""
    from bs4 import BeautifulSoup
    from scrapers.amazon_scraper import parse_product
    html = ('<div data-component-type="s-search-result" data-asin="B0TEST1234"><h2><span>Samsung</span></h2>'
            '<h2><a href="/dp/B0TEST1234"><span>Samsung Galaxy A56 5G Dual SIM 8GB RAM 256GB Awesome Graphite</span></a></h2>'
            '<span class="a-price"><span class="a-offscreen">EGP 21,999.00</span></span></div>')
    card = BeautifulSoup(html, "html.parser").select_one("div")
    p = parse_product(card, "2026-11-25T10:00:00+00:00", brands=BRANDS)
    assert p["title"].startswith("Samsung Galaxy A56") and p["source_product_id"] == "B0TEST1234"


def test_storage_written_without_b():
    assert is_phone_title("REDMI Note 17 Pro 5G Smartphone 12G+256G Black - 18-Month Warranty", BRANDS)
    assert not is_phone_title("Samsung Galaxy 5G charger", BRANDS)          # "5G" is the network, not a size


@pytest.mark.parametrize("brand,title,model", [
    ("OPPO", "A6 Pro Android Smartphone 5G, 8GB RAM, 256GB Storage, 6.57 inches AMOLED Display", "Oppo A6 Pro"),
    ("realme", "15T 5G AI Phone, 256GB Storage, 12GB RAM, Flowing Silver", "Realme 15t"),
    ("vivo", "Y21D Dual SIM Smartphone - 6GB RAM, 256GB Storage, 6.68-inch 90Hz Display", "Vivo Y21d"),
    ("Infinix", "HOT 60 Pro+ Smartphone – 6.78 Inches FHD+ 120Hz Display, 8+8GB RAM, 256GB Storage", "Infinix Hot 60 Pro+"),
])
def test_amazon_brand_heading_is_put_in_front_of_a_title_without_brand(brand, title, model):
    """Probe 25 Nov: Amazon.eg cards for these brands say the brand only in a small heading."""
    from bs4 import BeautifulSoup
    from scrapers.amazon_scraper import parse_product
    from transform.cleaning import parse_title
    html = (f'<div data-component-type="s-search-result" data-asin="B0TEST1234"><h2><span>{brand}</span></h2>'
            f'<h2><a href="/dp/B0TEST1234"><span>{title}</span></a></h2></div>')
    p = parse_product(BeautifulSoup(html, "html.parser").select_one("div"), "2026-11-25T10:00:00+00:00", brands=BRANDS)
    assert p is not None and p["title"].startswith(brand + " ")
    assert parse_title(p["title"])["model"] == model


def test_noon_card_skips_placeholder_and_icons_for_the_photo():
    """Noon's card carousel can start with media-placeholder.svg (seen 25 Nov 2026)."""
    from bs4 import BeautifulSoup
    from scrapers.noon_scraper import noon_product_image, parse_product_card
    html = """<div><a href="/egypt-en/galaxy-a17/N70123456V/p/">
      <img alt="placeholder" src="https://f.nooncdn.com/s/app/com/noon/images/media-placeholder.svg">
      <img alt="Samsung Galaxy A17" loading="lazy" src="https://f.nooncdn.com/p/pzsku/Z31/45/_/1774535660/afd4.jpg?width=800">
      <img alt="wishlist" src="https://f.nooncdn.com/s/app/com/noon/icons/wishlistV2.svg">
      <span data-qa="plp-product-box-name">Samsung Galaxy A17 128GB</span><strong class="amount">7,999</strong></a></div>"""
    card = BeautifulSoup(html, "html.parser")
    assert noon_product_image(card) == "https://f.nooncdn.com/p/pzsku/Z31/45/_/1774535660/afd4.jpg?width=800"
    assert parse_product_card(card, "2026-11-25T07:00:00")["image_url"].startswith("https://f.nooncdn.com/p/")
    only_icons = BeautifulSoup('<div><img src="https://f.nooncdn.com/s/app/com/noon/icons/x.svg"></div>', "html.parser")
    assert noon_product_image(only_icons) is None
