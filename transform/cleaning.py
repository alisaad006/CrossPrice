"""Shared cleaning logic for CrossPrice Amazon and Noon records.

This module centralizes title parsing and product normalization.
It replaces the old transform/cleaning.py (same file name, same import path).
The Bronze/Silver MinIO integration lives in silver_pipeline.py.
"""
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Any


COLORS = [
    "Cosmic Orange", "Deep Blue", "Mist Blue", "Light Gold",
    "Ultramarine", "Midnight", "Space Black", "Silver", "White",
    "Black", "Blue", "Pink", "Green", "Teal", "Lavender",
    "Sage", "Burgundy", "Glacier",
]


def clean_price(value: Any):
    """Return price as a numeric float; never add display separators."""
    if value is None or value == "":
        return None
    try:
        return float(Decimal(str(value).replace(",", "").strip()))
    except (InvalidOperation, ValueError, TypeError):
        return None


def clean_rating(value: Any):
    """Return rating as a float between 0 and 5, otherwise None."""
    if value is None or value == "" or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        match = re.search(r"\d+(?:\.\d+)?", str(value))
        if not match:
            return None
        number = float(match.group(0))
    return number if 0 <= number <= 5 else None


AVAILABILITY_VALUES = ("in_stock", "low_stock", "out_of_stock")


def normalize_availability(value: Any):
    """Map free-text Amazon/Noon availability to one fixed vocabulary.

    Returns "in_stock", "low_stock", "out_of_stock", or None when the text is
    empty or not recognized (never guessed). Order matters: "out of stock" and
    "only 3 left in stock" must be checked before the generic "in stock".
    """
    if not isinstance(value, str) or not value.strip():
        return None
    text = " ".join(value.lower().split())

    if any(t in text for t in (
        "out of stock", "sold out", "unavailable", "غير متوفر", "نفد",
    )):
        return "out_of_stock"
    if re.search(r"\bleft\b|متبقي|باقي", text):
        return "low_stock"
    if any(t in text for t in (
        "in stock", "available", "ships within", "متوفر",
    )):
        return "in_stock"
    return None


def _parse_aware_timestamp(value: Any):
    """Return a timezone-aware datetime, or None if value has no valid offset."""
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo is not None else None


def _normalize_timestamp(value: Any):
    """Return ISO-8601 with offset. No timezone is ever guessed.

    Scrapers already emit ISO-8601 with a timezone, so valid values are only
    re-formatted. A value without a timezone is returned unchanged and gets
    flagged in clean_product().
    """
    parsed = _parse_aware_timestamp(value)
    return parsed.isoformat(timespec="seconds") if parsed else value


def _add_flag(flags: list, flag: str) -> None:
    if flag not in flags:
        flags.append(flag)


def parse_title(title: Any) -> dict:
    """Extract common product fields from a title in one shared place."""
    title = title if isinstance(title, str) else ""
    lower = title.lower()

    brand = "Apple" if re.search(r"\bapple\b|\biphone\b", title, re.I) else None

    model_match = re.search(
        r"\biPhone\s+(Air|18|17|16|15|14|13|12|11|SE)(\s+(?:Pro\s*Max|Pro|Plus))?\b",
        title, re.I
    )
    model = None
    if model_match:
        generation = model_match.group(1).strip()
        suffix = re.sub(r"\s+", " ", (model_match.group(2) or "").strip())
        model = f"iPhone {generation}"
        if suffix:
            model += f" {suffix}"
        model = re.sub(r"\s+", " ", model).strip()

    storage = None
    storage_match = re.search(r"\b(1|2)\s*TB\b|\b(64|128|256|512|1024|2048)\s*GB\b", title, re.I)
    if storage_match:
        raw_storage = re.sub(r"\s+", "", storage_match.group(0)).upper()
        tb_match = re.fullmatch(r"(\d+)TB", raw_storage)
        if tb_match:
            storage = f"{int(tb_match.group(1)) * 1024}GB"
        else:
            storage = raw_storage

    color = None
    for candidate in sorted(COLORS, key=len, reverse=True):
        if re.search(r"\b" + re.escape(candidate) + r"\b", title, re.I):
            color = candidate
            break

    if re.search(r"\b(?:e-?sim)\s+only\b", lower):
        sim_type = "eSIM only"
    elif re.search(r"nano\s*sim\s*(?:\+|&|and)\s*e\s*[- ]?sim", lower):
        sim_type = "Nano SIM + eSIM"
    elif re.search(r"\bnano\s*sim\b", lower):
        sim_type = "Nano SIM"
    elif re.search(r"\be\s*[- ]?sim\b|\besim\b", lower):
        sim_type = "eSIM"
    else:
        sim_type = None

    if "middle east version" in lower:
        version = "Middle East Version"
    elif "international version" in lower or "international specs" in lower:
        version = "International Version"
    else:
        version = None

    return {
        "brand": brand,
        "model": model,
        "storage": storage,
        "color": color,
        "sim_type": sim_type,
        "version": version,
    }


def clean_product(product: dict) -> dict:
    """Normalize one Amazon/Noon record while retaining its original title."""
    product = dict(product)
    title = product.get("title")
    fields = parse_title(title)

    quality_flags = list(product.get("quality_flags") or [])
    title_text = title.lower() if isinstance(title, str) else ""
    if any(token in title_text for token in ("tax paid but", "8 or more", "max 2 at a time")):
        _add_flag(quality_flags, "title_may_contain_scraping_noise")

    if _parse_aware_timestamp(product.get("scraped_at")) is None:
        _add_flag(quality_flags, "scraped_at_missing_or_without_timezone")

    raw_availability = product.get("availability")
    availability = normalize_availability(raw_availability)
    if availability is None and isinstance(raw_availability, str) and raw_availability.strip():
        _add_flag(quality_flags, "availability_unrecognized")

    result = {
        "title": title,
        "price": clean_price(product.get("price")),
        "currency": product.get("currency"),
        "url": product.get("url"),
        "source": product.get("source"),
        "scraped_at": _normalize_timestamp(product.get("scraped_at")),
        "availability": availability,
        "rating": clean_rating(product.get("rating")),
        "image_url": product.get("image_url"),
        "brand": fields["brand"],
        "model": fields["model"],
        "storage": fields["storage"],
        "color": fields["color"],
        "quality_flags": quality_flags,
        "sim_type": fields["sim_type"],
        "version": fields["version"],
    }
    return result


def clean_records(records):
    if not isinstance(records, list):
        raise ValueError("Expected a JSON list of product records.")
    return [clean_product(record) for record in records]