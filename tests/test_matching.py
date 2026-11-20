"""Product matching rules (transform/product_matching.py). Plain Python - no Spark needed.

    python -m pytest tests/test_matching.py
"""

import hashlib
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))

from transform.cleaning import parse_title  # noqa: E402
from transform.product_matching import (canonical_condition, canonical_model, condition_label,  # noqa: E402
                                        listing_key_value, product_key_value, storage_label)


@pytest.mark.parametrize("raw, expected", [
    ("iPhone 17 Pro Max", "iPhone 17 Pro Max"),
    ("iPhone 17 Promax", "iPhone 17 Pro Max"),
    ("iphone 17 pro  max", "iPhone 17 Pro Max"),
    ("IPHONE 17 PROMAX", "iPhone 17 Pro Max"),
    ("iPhone17 Pro", "iPhone 17 Pro"),
    ("iPhone 16e", "iPhone 16e"),
    ("iPhone 16E", "iPhone 16e"),
    ("iPhone Air", "iPhone Air"),
    ("iphone se", "iPhone SE"),
    ("iPhone XR", "iPhone XR"),
    ("iPhone 15 Plus", "iPhone 15 Plus"),
    ("Galaxy S24+", "Galaxy S24 Plus"),
    ("galaxy s24 ultra", "Galaxy S24 Ultra"),
    ("Galaxy Z Fold 6", "Galaxy Z Fold 6"),
    ("  ", None),
    (None, None),
])
def test_canonical_model(raw, expected):
    assert canonical_model(raw) == expected


def test_canonical_model_keeps_silver_names_unchanged():
    """Every model Silver writes for the real titles must come out the same (no surprise renames)."""
    for title in ["Apple iPhone 17 Pro Max 256GB Cosmic Orange", "Apple iPhone 16e 128GB Black",
                  "Apple iPhone Air 256GB Light Gold", "Apple iPhone 13 128GB Blue (Renewed)",
                  "Apple iPhone 18 Pro Max 1TB Burgundy", "Apple iPhone 16 Plus 128GB White"]:
        model = parse_title(title)["model"]
        assert canonical_model(model) == model, title


@pytest.mark.parametrize("raw, expected", [
    ("New", "new"), ("new", "new"), (None, "new"), ("", "new"), ("something odd", "new"),
    ("Refurbished", "refurbished"), ("Renewed", "refurbished"), ("renewed premium", "refurbished"),
    ("Used", "used"), ("Pre-Owned", "used"),
])
def test_canonical_condition(raw, expected):
    assert canonical_condition(raw) == expected


def test_labels():
    assert condition_label("renewed") == "Refurbished"
    assert storage_label(256) == "256GB"
    assert storage_label(1024) == "1TB"
    assert storage_label(2048) == "2TB"
    assert storage_label(None) is None


def key(model="iPhone 17", storage=256, condition="New", brand="Apple", category="mobiles"):
    return product_key_value(category, brand, model, storage, condition)


def test_same_phone_on_both_stores_gets_the_same_key():
    assert key() == key(model="iphone 17", brand=" apple ", category="Mobiles")
    assert key(model="iPhone 17 Pro Max") == key(model="iPhone 17 Promax")


def test_storage_and_condition_split_products():
    assert key(storage=256) != key(storage=512)
    assert key(condition="New") != key(condition="Refurbished")
    assert key(condition="Refurbished") == key(condition="Renewed")
    assert key(model="iPhone 16") != key(model="iPhone 16e")
    assert key(model="iPhone 17 Pro") != key(model="iPhone 17 Pro Max")


def test_key_is_deterministic_16_hex():
    k = key()
    assert k == key() and len(k) == 16 and int(k, 16) >= 0


def test_unmatchable_rows_get_no_key():
    assert key(model=None) is None
    assert key(storage=None) is None


def test_key_is_identical_to_the_earlier_stub_for_canonical_values():
    """George's stub hashed lower(category)|lower(brand)|lower(model)|storage_gb|lower(condition).
    For names Silver already writes canonically the key must not change, so earlier runs stay valid."""
    stub = hashlib.sha256("mobiles|apple|iphone 17|256|new".encode()).hexdigest()[:16]
    assert key() == stub


def test_listing_key():
    assert listing_key_value("amazon", "B0ABC12345") == hashlib.sha256(b"amazon|B0ABC12345").hexdigest()[:16]
    assert listing_key_value("amazon", "B0ABC12345") != listing_key_value("noon", "B0ABC12345")
    assert listing_key_value("noon", None) is None
