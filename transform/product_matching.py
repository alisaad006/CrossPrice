"""Product matching: decide which listings on Amazon.eg and Noon are the SAME phone.

Rule (docs/data_contract.md):
    same product  <=>  same category + brand + model + storage_gb + condition
    color, SIM type and region version are NOT part of the match.

Silver already parses brand/model/storage from the title (transform/cleaning.py).
This module only makes the values comparable across stores:
    "iPhone 17 Promax" / "iphone 17 pro  max"  -> "iPhone 17 Pro Max"
    "Galaxy S25+"                               -> "Galaxy S25 Plus"   ("Redmi Note 14 Pro+" keeps its +)
    "Renewed" / "refurbished"                   -> "refurbished"

Plain Python first (unit-tested without Spark), then thin Spark wrappers used by Gold:
    product_key(df) -> Column     16-char hex, same on every run and machine
    listing_key(df) -> Column     16-char hex of source | source_product_id
"""

from __future__ import annotations

import hashlib
import re

KEY_LENGTH = 16

# word -> how it is written in a canonical model name
_WORD_CASE = {
    "iphone": "iPhone", "galaxy": "Galaxy", "pro": "Pro", "max": "Max", "plus": "Plus", "mini": "Mini",
    "air": "Air", "ultra": "Ultra", "fold": "Fold", "flip": "Flip", "edge": "Edge", "note": "Note",
    "se": "SE", "xr": "XR", "xs": "XS", "x": "X", "fe": "FE", "z": "Z", "duo": "Duo",
    "nova": "nova", "gt": "GT", "pro+": "Pro+", "y": "Y", "v": "V",
}
_CONDITIONS = {
    "new": "new", "brand new": "new",
    "refurbished": "refurbished", "renewed": "refurbished", "renewed premium": "refurbished",
    "used": "used", "pre-owned": "used", "preowned": "used", "pre owned": "used",
}
_CONDITION_LABEL = {"new": "New", "refurbished": "Refurbished", "used": "Used"}


def _blank(value) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def canonical_model(model) -> str | None:
    """'iPhone 17 Promax' -> 'iPhone 17 Pro Max'; 'IPHONE 16E' -> 'iPhone 16e'; None stays None."""
    if _blank(model):
        return None
    text = str(model).strip()
    text = re.sub(r"(?i)\bpro\s*max\b", "pro max", text)       # Promax / ProMax / Pro  Max
    text = re.sub(r"(?<=\d)\s*\+\s*$", " plus", text)           # Galaxy S24+ -> Galaxy S24 Plus (but Pro+ stays)
    text = re.sub(r"(?i)\biphone(?=\d)", "iphone ", text)       # iPhone17 -> iPhone 17
    words = []
    for word in text.split():
        low = word.lower()
        if low in _WORD_CASE:
            words.append(_WORD_CASE[low])
        elif re.fullmatch(r"\d+e", low):                         # 16e is its own model
            words.append(low)
        elif re.fullmatch(r"i[3579]-\w+", low):                  # laptops: i7-13620H stays lower-case i
            words.append("i" + word[1:].upper())
        elif re.fullmatch(r"[a-z]\d+", low):                     # s24, a55, m15
            words.append(low.upper())
        else:
            words.append(word[:1].upper() + word[1:])
    return " ".join(words)


def canonical_condition(condition) -> str:
    """Silver writes New / Refurbished / Used; anything unknown counts as new (same as Silver)."""
    if _blank(condition):
        return "new"
    return _CONDITIONS.get(re.sub(r"\s+", " ", str(condition).strip().lower()), "new")


def condition_label(condition) -> str:
    return _CONDITION_LABEL[canonical_condition(condition)]


def storage_label(storage_gb) -> str | None:
    """256 -> '256GB', 1024 -> '1TB'."""
    if storage_gb is None:
        return None
    gb = int(storage_gb)
    return f"{gb // 1024}TB" if gb >= 1024 and gb % 1024 == 0 else f"{gb}GB"


def _hash(*parts) -> str:
    text = "|".join("" if p is None else str(p) for p in parts)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:KEY_LENGTH]


def product_key_value(category, brand, model, storage_gb, condition) -> str | None:
    """Key of one phone. None when the row can't be matched (no model or no storage)."""
    model = canonical_model(model)
    if model is None or storage_gb is None:
        return None
    category = "" if _blank(category) else str(category).strip().lower()
    brand = "" if _blank(brand) else str(brand).strip().lower()
    return _hash(category, brand, model.lower(), int(storage_gb), canonical_condition(condition))


def listing_key_value(source, source_product_id) -> str | None:
    if _blank(source) or _blank(source_product_id):
        return None
    return _hash(str(source).strip().lower(), str(source_product_id).strip())


# ---------------------------------------------------------------- Spark wrappers
# Imported lazily so the plain-Python part above needs no Spark (fast tests, no Java).

_UDF_CACHE = []


def _udfs():
    """Built once per process. Plain lambdas (no type hints) so Spark uses a normal Python UDF."""
    if not _UDF_CACHE:
        from pyspark.sql import functions as F
        from pyspark.sql.types import StringType
        _UDF_CACHE.extend([
            F.udf(lambda c, b, m, s, k: product_key_value(c, b, m, s, k), StringType()),
            F.udf(lambda src, pid: listing_key_value(src, pid), StringType()),
            F.udf(lambda m: canonical_model(m), StringType()),
            F.udf(lambda c: condition_label(c), StringType()),
            F.udf(lambda gb: storage_label(gb), StringType()),
        ])
    return _UDF_CACHE


def product_key(df=None):
    """Spark Column with the product key (used by spark_jobs/gold_tables.add_keys)."""
    from pyspark.sql import functions as F
    udf = _udfs()[0]
    return udf(F.col("category"), F.col("brand"), F.col("model"), F.col("storage_gb").cast("int"), F.col("condition"))


def listing_key(df=None):
    from pyspark.sql import functions as F
    return _udfs()[1](F.col("source"), F.col("source_product_id"))


def canonical_model_col(col: str = "model"):
    from pyspark.sql import functions as F
    return _udfs()[2](F.col(col))


def condition_label_col(col: str = "condition"):
    from pyspark.sql import functions as F
    return _udfs()[3](F.col(col))


def storage_label_col(col: str = "storage_gb"):
    from pyspark.sql import functions as F
    return _udfs()[4](F.col(col).cast("int"))
