"""Normalise and tokenise questions in Arabic, English and Franco-Arabic."""
import re

_AR_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_DIACRITICS = re.compile(r"[ً-ْٰـ]")  # harakat + tatweel
_ARABIC = re.compile(r"[؀-ۿ]")


def is_arabic(s: str) -> bool:
    return len(_ARABIC.findall(s)) >= 2


def normalise(s: str) -> str:
    s = s.translate(_AR_DIGITS).lower()
    s = _DIACRITICS.sub("", s)
    s = re.sub("[إأآٱ]", "ا", s)
    s = s.replace("ى", "ي").replace("ة", "ه").replace("ؤ", "و").replace("ئ", "ي")
    s = re.sub(r"(\d),(\d{3})", r"\1\2", s)          # 50,000 -> 50000
    s = re.sub(r"(\d)\s*(k)\b", r"\1 \2", s)          # 50k -> 50 k
    # split numbers from words (iphone17, 256gb, 17pro, 1tb) but keep Franco words like "ta7t", "3ala"
    s = re.sub(r"([a-z\u0600-\u06ff])(\d{2,})", r"\1 \2", s)
    s = re.sub(r"(\d{2,})([a-z\u0600-\u06ff])", r"\1 \2", s)
    s = re.sub(r"\b(\d)(tb|t|\u062a\u064a\u0631\u0627)\b", r"\1 \2", s)
    s = re.sub(r"[^\w\s]", " ", s)                   # punctuation (Arabic ؟ too)
    return re.sub(r"\s+", " ", s).strip()


def tokenize(s: str) -> list:
    return normalise(s).split()
