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
    for t in NOON_TARGETS:
        assert t["category"] and t["url"].startswith("https://www.noon.com/")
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
