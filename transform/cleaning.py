"""Shared cleaning logic for CrossPrice Amazon and Noon records.

This module centralizes title parsing and product normalization.
The Bronze/Silver MinIO integration belongs in the pipeline layer because
the repository's existing read_bronze() and MinIO client configuration were
not included with the supplied files.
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


def clean_price(value):
    if value is None or value == "":
        return None

    try:
        raw_value = str(value).strip()

        # Remove EGP prefix if it exists
        if raw_value.upper().startswith("EGP"):
            raw_value = raw_value[3:].strip()

        return float(Decimal(raw_value.replace(",", "").strip()))

    except (InvalidOperation, ValueError, TypeError):
        return None


def _normalize_timestamp(value: Any, assume_offset: str = "+03:00"):
    """Return ISO-8601 timestamp with offset.

    Existing offsets are preserved. Noon sample timestamps have no offset;
    for the supplied Egypt Noon data, +03:00 is assumed (Egypt local time on
    2026-10-15). Change this assumption if the scraper's timezone differs.
    """
    if not isinstance(value, str) or not value.strip():
        return value
    text = value.strip()
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = datetime.fromisoformat(text + assume_offset)
        return parsed.isoformat(timespec="seconds")
    except ValueError:
        return value


def parse_title(title: Any) -> dict:
    """Extract common product fields from a title in one shared place."""
    title = title if isinstance(title, str) else ""
    lower = title.lower()

    brand = "Apple" if re.search(r"\bapple\b|\biphone\b", title, re.I) else None

    model_match = re.search(
        r"\biPhone\s*(Air|18|17|16|15|14|13|12|11|SE)?\s*(Pro\s*Max|Pro|Plus|e)?",
        title, re.I
    )
    model = None
    if model_match:
        generation = (model_match.group(1) or "").strip()
        suffix = re.sub(r"\s+", " ", (model_match.group(2) or "").strip())
        model = "iPhone" + (f" {generation}" if generation else "")
        if suffix and suffix.lower() != "e":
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
        if "title_may_contain_scraping_noise" not in quality_flags:
            quality_flags.append("title_may_contain_scraping_noise")

    availability = product.get("availability")
    if isinstance(availability, str) and availability.strip().lower() == "in stock":
        availability = "In Stock"

    result = {
        "title": title,
        "price": clean_price(product.get("price")),
        "currency": product.get("currency"),
        "url": product.get("url"),
        "source": product.get("source"),
        "scraped_at": _normalize_timestamp(product.get("scraped_at")),
        "availability": availability,
        "rating": product.get("rating"),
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
