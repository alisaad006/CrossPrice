"""
transform/validation.py

Validation step of the CrossPrice pipeline.
Runs AFTER cleaning.py. Every record is checked:
  - passes all checks  -> goes to the `valid` list
  - fails any check    -> goes to the `quarantine` list (kept for review, never deleted)
"""

import math
from typing import Any, Dict, List, Optional, Tuple

# A record is just a dictionary, e.g. {"title": "...", "price": 49999.0, ...}
Record = Dict[str, Any]

# ---------------------------------------------------------------------------
# Constants (kept at the top so they are easy to change)
# ---------------------------------------------------------------------------
MIN_PRICE = 1000                         # below this it's probably an accessory
ALLOWED_SOURCES = {"amazon", "noon"}     # strict, case-sensitive whitelist

# Fields that must exist and not be empty
REQUIRED_FIELDS = ("title", "price", "url", "source")


# ---------------------------------------------------------------------------
# Individual checks (read-only: they never modify the record)
# ---------------------------------------------------------------------------
def check_price_range(record: Record) -> bool:
    """True if price is a real number and >= MIN_PRICE."""
    price = record.get("price")

    # bool is a subclass of int in Python (True == 1), so reject it explicitly
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        return False  # covers None and strings

    # NaN and infinity are numbers technically, but not valid prices
    if math.isnan(price) or math.isinf(price):
        return False

    return price >= MIN_PRICE


def check_url_format(record: Record) -> bool:
    """True if url is a string starting with http:// or https://."""
    url = record.get("url")

    if not isinstance(url, str):  # covers None
        return False

    # str.startswith accepts a tuple of prefixes
    return url.startswith(("http://", "https://"))


def check_source_whitelist(record: Record) -> bool:
    """True only if source is exactly 'amazon' or 'noon' (case-sensitive)."""
    source = record.get("source")

    if not isinstance(source, str):  # covers None
        return False

    return source in ALLOWED_SOURCES


# ---------------------------------------------------------------------------
# Basic "not empty" check (the original check, kept as the foundation)
# ---------------------------------------------------------------------------
def _has_required_fields(record: Record) -> bool:
    """True if title, price, url and source are all present and not empty."""
    for field in REQUIRED_FIELDS:
        value = record.get(field)
        if value is None:
            return False
        if isinstance(value, str) and value.strip() == "":
            return False
    return True


# ---------------------------------------------------------------------------
# Combined check
# ---------------------------------------------------------------------------
def get_quarantine_reason(record: Record) -> Optional[str]:
    """
    Return why a record failed, or None if it is valid.
    The first failing check decides the reason.
    """
    if not _has_required_fields(record):
        return "missing field"
    if not check_price_range(record):
        return "price out of range"
    if not check_url_format(record):
        return "invalid url"
    if not check_source_whitelist(record):
        return "invalid source"
    return None


def is_valid_record(record: Record) -> bool:
    """A record is valid only if every check passes."""
    return get_quarantine_reason(record) is None


# ---------------------------------------------------------------------------
# Batch validation
# ---------------------------------------------------------------------------
def validate_products(records: List[Record]) -> Tuple[List[Record], List[Record]]:
    """
    Split records into (valid, quarantine).
    Every record goes to exactly one list, so nothing is lost.
    Quarantined records get a `quarantine_reason` field (added on a copy,
    so the original input records are not modified).
    """
    valid: List[Record] = []
    quarantine: List[Record] = []

    for record in records:
        reason = get_quarantine_reason(record)
        if reason is None:
            valid.append(record)
        else:
            quarantined = dict(record)            # copy, don't touch the original
            quarantined["quarantine_reason"] = reason
            quarantine.append(quarantined)

    # Safety net: no record may be lost
    assert len(records) == len(valid) + len(quarantine), (
        f"Record count mismatch: {len(records)} in, "
        f"{len(valid)} valid + {len(quarantine)} quarantined"
    )

    return valid, quarantine


# ---------------------------------------------------------------------------
# Quick manual test: run `python transform/validation.py`
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    good = {"title": "Apple iPhone 15 128GB Black", "price": 49999.0,
            "url": "https://www.amazon.eg/dp/B0XXXXXXXX", "source": "amazon"}

    assert check_price_range(good) is True
    assert check_price_range({**good, "price": 250.0}) is False
    assert check_price_range({**good, "price": None}) is False
    assert check_price_range({**good, "price": "49999"}) is False

    assert check_url_format(good) is True
    assert check_url_format({**good, "url": "www.amazon.eg/dp/B0XXXXXXXX"}) is False
    assert check_url_format({**good, "url": None}) is False

    assert check_source_whitelist({**good, "source": "noon"}) is True
    assert check_source_whitelist({**good, "source": "Amazon"}) is False
    assert check_source_whitelist({**good, "source": "jumia"}) is False
    assert check_source_whitelist({**good, "source": None}) is False

    samples = [
        good,
        {**good, "price": 250.0},
        {**good, "url": "www.amazon.eg"},
        {**good, "source": "jumia"},
        {**good, "title": ""},
        {"title": None, "price": None, "url": None, "source": None},
    ]
    ok, bad = validate_products(samples)
    assert len(samples) == len(ok) + len(bad)
    print(f"valid={len(ok)}, quarantine={len(bad)}")
    for r in bad:
        print(" -", r["quarantine_reason"])
    print("All tests passed")