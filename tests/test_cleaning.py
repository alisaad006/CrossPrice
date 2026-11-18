"""Tests for transform/cleaning.py - plain Python, run anywhere (no Spark needed).

    python -m pytest tests/test_cleaning.py -v

Titles below are real titles seen in Bronze.
"""

import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))

from transform.cleaning import (canonical_url, clean_price, clean_product,  # noqa: E402
                                clean_rating, clean_records, normalize_source,
                                normalize_timestamp, parse_title, product_id_from_url,
                                stock_status)

# title -> (model, storage, storage_gb, color, sim_type, version, condition)
TITLES = {
    "Apple iPhone 18 Pro 512 GB (Nano SIM + eSIM) Burgundy 5G With FaceTime - International Version":
        ("iPhone 18 Pro", "512GB", 512, "Burgundy", "Nano SIM + eSIM", "International Version", "New"),
    "Apple iPhone Duo 512 GB (eSIM only) Star White 5G":
        ("iPhone Duo", "512GB", 512, "Star White", "eSIM only", None, "New"),
    "Apple iPhone 17 Pro 256 GB (eSIM only) Cosmic Orange 5G":
        ("iPhone 17 Pro", "256GB", 256, "Cosmic Orange", "eSIM only", None, "New"),
    "Apple iPhone 18 Pro Max 256GB (eSIM only) Deep Blue":
        ("iPhone 18 Pro Max", "256GB", 256, "Deep Blue", "eSIM only", None, "New"),
    "Apple iPhone 18 Pro 2TB (Nano SIM + eSIM) Silver":
        ("iPhone 18 Pro", "2TB", 2048, "Silver", "Nano SIM + eSIM", None, "New"),
    "Apple iPhone 16 Plus 256GB Ultramarine 5G With FaceTime - Middle East Version":
        ("iPhone 16 Plus", "256GB", 256, "Ultramarine", None, "Middle East Version", "New"),
    "Apple Refurbished IPhone 16 Pro Max 512GB Desert Titanium":
        ("iPhone 16 Pro Max", "512GB", 512, "Desert Titanium", None, None, "Refurbished"),
    "Apple iPhone 16e 128GB White":
        ("iPhone 16e", "128GB", 128, "White", None, None, "New"),
    "Apple iPhone 15 Pro Max 256GB Natural Titanium - Middle East Version":
        ("iPhone 15 Pro Max", "256GB", 256, "Natural Titanium", None, "Middle East Version", "New"),
    "Apple iPhone 16 Pro 128GB Black Titanium, Dual SIM":
        ("iPhone 16 Pro", "128GB", 128, "Black Titanium", "Dual SIM", None, "New"),
    "Apple iPhone Air 256GB Sky Blue":
        ("iPhone Air", "256GB", 256, "Sky Blue", None, None, "New"),
    "Apple iPhone 13 128GB Space Grey (Renewed)":
        ("iPhone 13", "128GB", 128, "Space Gray", None, None, "Refurbished"),
    # seen in the full Bronze history (Nov 17 run)
    "Apple iPhone 17 Pro Max Deep Blue 256 Gigabyte Nano + eSIM 5G with FaceTime -Middle East Version":
        ("iPhone 17 Pro Max", "256GB", 256, "Deep Blue", "Nano SIM + eSIM", "Middle East Version", "New"),
    "Apple iPhone 17 Sage Green 512 Gigabyte Nano + eSIM 5G with FaceTime -Middle East Version":
        ("iPhone 17", "512GB", 512, "Sage Green", "Nano SIM + eSIM", "Middle East Version", "New"),
    "Apple iPhone Duo 1TB (eSIM only) Night Sky 5G - International Version":
        ("iPhone Duo", "1TB", 1024, "Night Sky", "eSIM only", "International Version", "New"),
    "Apple iPhone 17 (256 GB) - Saga with Face ID | Tax Paid | 2 Years Official Warranty":
        ("iPhone 17", "256GB", 256, "Sage", None, None, "New"),
    "iPhone 15 Plus":
        ("iPhone 15 Plus", None, None, None, None, None, "New"),
    "Samsung Galaxy S25 Ultra, 12GB RAM, 512GB, Titanium Black":
        ("Galaxy S25 Ultra", "512GB", 512, "Titanium Black", None, None, "New"),
}


@pytest.mark.parametrize("title,expected", TITLES.items())
def test_parse_title(title, expected):
    r = parse_title(title)
    got = (r["model"], r["storage"], r["storage_gb"], r["color"], r["sim_type"], r["version"], r["condition"])
    assert got == expected


def test_16e_is_not_merged_with_16():
    assert parse_title("Apple iPhone 16e 128GB")["model"] != parse_title("Apple iPhone 16 128GB")["model"]


def test_brand_detection():
    assert parse_title("iPhone 17 Pro 256GB Silver")["brand"] == "Apple"     # no "Apple" word
    assert parse_title("Xiaomi Redmi Note 14 256GB")["brand"] == "Xiaomi"
    assert parse_title("Some Random Phone 128GB")["brand"] is None


def test_bad_titles_do_not_crash():
    for value in (None, "", 123, "   "):
        r = parse_title(value)
        assert r["model"] is None and r["condition"] == "New"


@pytest.mark.parametrize("raw,expected", [
    ("EGP 74,426.37", 74426.37), ("49,184", 49184.0), ("86999.0", 86999.0), (86999.0, 86999.0),
    ("", None), (None, None), ("1.2.3", None), ("-5", -5.0),
])
def test_clean_price(raw, expected):
    assert clean_price(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("4.6 out of 5 stars, rating details", 4.6), ("4.5", 4.5), (4.5, 4.5), ("n/a", None), (None, None),
])
def test_clean_rating(raw, expected):
    assert clean_rating(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("2026-10-08T22:24:49.328687+03:00", "2026-10-08T19:24:49+00:00"),  # converted to UTC
    ("2026-10-08 22:24:38", "2026-10-08T22:24:38+00:00"),               # old Noon = already UTC
    ("2026-10-17T09:28:04Z", "2026-10-17T09:28:04+00:00"),
    ("not a date", None), (None, None),
])
def test_normalize_timestamp(raw, expected):
    assert normalize_timestamp(raw) == expected


@pytest.mark.parametrize("raw,expected", [
    ("In Stock", "in_stock"), ("Currently unavailable.", "out_of_stock"),
    ("Only 2 left in stock", "low_stock"), (None, "unknown"), ("", "unknown"),
])
def test_stock_status(raw, expected):
    assert stock_status(raw) == expected


def test_source_id_and_url():
    assert normalize_source("amazon.eg") == "amazon"
    assert product_id_from_url("https://www.amazon.eg/x/dp/B0DGHYDZR9/ref=sr_1_1?x=1") == "B0DGHYDZR9"
    assert product_id_from_url("https://www.noon.com/egypt-en/x/N53432547A/p/?o=x", "noon") == "N53432547A"
    assert canonical_url("https://www.amazon.eg/Apple-iPhone/dp/B0DGHYDZR9/ref=sr_1_1?x=1") == \
        "https://www.amazon.eg/dp/B0DGHYDZR9"
    assert canonical_url("https://www.noon.com/egypt-en/x/N1/p/?o=abc") == "https://www.noon.com/egypt-en/x/N1/p/"


def test_clean_product_old_noon_record():
    old = {"title": "iPhone 15 128GB Blue", "price": "49,184", "url": "https://www.noon.com/egypt-en/x/N53432547A/p/",
           "source": "noon", "rate": "4.6", "rating": None, "scraped_at": "2026-10-08 22:24:38"}
    r = clean_product(old)
    assert r["rating"] == 4.6                       # old "rate" field used
    assert r["source_product_id"] == "N53432547A"   # filled from the URL
    assert r["category"] == "mobiles"
    assert r["currency"] == "EGP"
    assert r["scraped_at"] == "2026-10-08T22:24:38+00:00"
    assert r["price_raw"] == "49,184"               # original kept


def test_clean_product_noise_flag_and_records():
    rows = clean_records([{"title": "iPhone 16 128GB - max 2 at a time", "source": "amazon.eg"}])
    assert rows[0]["source"] == "amazon"
    assert "title_may_contain_scraping_noise" in rows[0]["quality_flags"]
    with pytest.raises(ValueError):
        clean_records({"not": "a list"})
