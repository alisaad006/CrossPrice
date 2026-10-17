"""
Unit tests for CrossPrice cleaning and validation logic.
Run with:  pytest tests/          (if pytest is installed)
       or:  python tests/test_mini.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from transform.cleaning import clean_price, clean_rating, parse_title, normalize_availability
from transform.validation import (
    check_price_range,
    check_url_format,
    check_source_whitelist,
    validate_products,
)


# ── clean_price ────────────────────────────────────────────────────────────────

def test_clean_price_float():
    assert clean_price(49999.0) == 49999.0

def test_clean_price_string_comma():
    assert clean_price("45,999") == 45999.0

def test_clean_price_string_with_egp():
    # حروف غير رقمية — clean_price يشيل الفواصل بس مش الحروف
    # Decimal("EGP49999") سيرفع InvalidOperation → ترجع None
    assert clean_price("EGP 49999") is None

def test_clean_price_none():
    assert clean_price(None) is None

def test_clean_price_empty():
    assert clean_price("") is None

def test_clean_price_integer():
    assert clean_price(50000) == 50000.0


# ── clean_rating ───────────────────────────────────────────────────────────────

def test_clean_rating_valid_float():
    assert clean_rating(4.5) == 4.5

def test_clean_rating_valid_string():
    assert clean_rating("4.5") == 4.5

def test_clean_rating_above_5():
    assert clean_rating(6.0) is None

def test_clean_rating_negative():
    assert clean_rating(-1.0) is None

def test_clean_rating_zero():
    assert clean_rating(0) == 0.0

def test_clean_rating_none():
    assert clean_rating(None) is None

def test_clean_rating_bool_rejected():
    assert clean_rating(True) is None


# ── parse_title ────────────────────────────────────────────────────────────────

def test_parse_title_full():
    r = parse_title("Apple iPhone 15 Pro Max 256GB Black")
    assert r["brand"] == "Apple"
    assert r["model"] == "iPhone 15 Pro Max"
    assert r["storage"] == "256GB"
    assert r["color"] == "Black"

def test_parse_title_1tb_converts_to_gb():
    r = parse_title("iPhone 15 Pro 1TB")
    assert r["storage"] == "1024GB"

def test_parse_title_iphone_alone_no_model():
    """FIX-08: 'iPhone' without a generation number must not produce a model."""
    r = parse_title("Apple iPhone case accessory")
    assert r["model"] is None

def test_parse_title_se():
    r = parse_title("Apple iPhone SE 128GB Midnight")
    assert r["model"] == "iPhone SE"

def test_parse_title_esim_only():
    r = parse_title("iPhone 15 Pro 256GB eSIM Only")
    assert r["sim_type"] == "eSIM only"

def test_parse_title_middle_east():
    r = parse_title("iPhone 15 128GB Middle East Version")
    assert r["version"] == "Middle East Version"

def test_parse_title_no_brand():
    r = parse_title("Samsung Galaxy S24")
    assert r["brand"] is None
    assert r["model"] is None


# ── normalize_availability ─────────────────────────────────────────────────────

def test_availability_in_stock():
    assert normalize_availability("In Stock") == "in_stock"

def test_availability_available():
    assert normalize_availability("Available") == "in_stock"

def test_availability_out_of_stock():
    assert normalize_availability("Out of Stock") == "out_of_stock"

def test_availability_low_stock():
    assert normalize_availability("Only 3 left in stock") == "low_stock"

def test_availability_none():
    assert normalize_availability(None) is None

def test_availability_empty():
    assert normalize_availability("") is None


# ── check_price_range ──────────────────────────────────────────────────────────

def test_check_price_valid():
    assert check_price_range({"price": 49999.0}) is True

def test_check_price_too_low():
    assert check_price_range({"price": 250.0}) is False

def test_check_price_string_rejected():
    assert check_price_range({"price": "49999"}) is False

def test_check_price_none_rejected():
    assert check_price_range({"price": None}) is False

def test_check_price_nan_rejected():
    import math
    assert check_price_range({"price": float("nan")}) is False


# ── check_url_format ──────────────────────────────────────────────────────────

def test_check_url_https():
    assert check_url_format({"url": "https://www.amazon.eg/dp/B0XXX"}) is True

def test_check_url_http():
    assert check_url_format({"url": "http://www.noon.com/product"}) is True

def test_check_url_no_scheme():
    assert check_url_format({"url": "www.amazon.eg"}) is False

def test_check_url_none():
    assert check_url_format({"url": None}) is False


# ── check_source_whitelist ────────────────────────────────────────────────────

def test_source_amazon():
    assert check_source_whitelist({"source": "amazon"}) is True

def test_source_noon():
    assert check_source_whitelist({"source": "noon"}) is True

def test_source_case_sensitive():
    assert check_source_whitelist({"source": "Amazon"}) is False

def test_source_unknown():
    assert check_source_whitelist({"source": "jumia"}) is False

def test_source_none():
    assert check_source_whitelist({"source": None}) is False


# ── validate_products (batch) ─────────────────────────────────────────────────

def test_validate_products_all_pass():
    good = [
        {"title": "iPhone 15", "price": 49999.0,
         "url": "https://amazon.eg/dp/B01", "source": "amazon"},
        {"title": "iPhone 16", "price": 55000.0,
         "url": "https://noon.com/p/B02", "source": "noon"},
    ]
    valid, rejected = validate_products(good)
    assert len(valid) == 2
    assert len(rejected) == 0

def test_validate_products_mixed():
    records = [
        {"title": "iPhone 15", "price": 49999.0,
         "url": "https://amazon.eg/dp/B01", "source": "amazon"},  # valid
        {"title": "iPhone", "price": 100.0,
         "url": "https://amazon.eg/dp/B02", "source": "amazon"},  # price too low
        {"title": "", "price": 49999.0,
         "url": "https://noon.com/p/B03", "source": "noon"},      # empty title
    ]
    valid, rejected = validate_products(records)
    assert len(valid) == 1
    assert len(rejected) == 2
    assert len(records) == len(valid) + len(rejected)


# ── runner (when invoked directly) ───────────────────────────────────────────

if __name__ == "__main__":
    import traceback
    tests = [(name, fn) for name, fn in list(globals().items()) if name.startswith("test_")]
    passed = failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"  PASS  {name}")
            passed += 1
        except Exception:
            print(f"  FAIL  {name}")
            traceback.print_exc()
            failed += 1
    total = passed + failed
    pct = round(passed / total * 100) if total else 0
    print(f"\n{'=' * 45}")
    print(f"Results: {passed}/{total} passed  ({pct}%)")
    print(f"{'=' * 45}")
