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
    s = re.sub(r"((?:\b[a-z]{2,}|[a-z]{2,}|[\u0600-\u06ff]))(\d{2,})", r"\1 \2", s)   # one letter + number stays: "a16", "s25"
    s = re.sub(r"(\d{2,})([a-z\u0600-\u06ff])", r"\1 \2", s)
    s = re.sub(r"\b(\d)(tb|t|\u062a\u064a\u0631\u0627)\b", r"\1 \2", s)
    s = re.sub(r"(?<=[a-z\u0600-\u06ff\d])\s*\+", " plus ", s)   # "Pro+", "S25+" -> "pro plus", "s25 plus"
    s = re.sub(r"[^\w\s]", " ", s)                   # punctuation (Arabic ؟ too)
    return re.sub(r"\s+", " ", s).strip()


# glued words people type: "promax", "بروماكس", "iphone15promax" (digits are split above)
_GLUED = [(re.compile(r"\bpromax\b"), "pro max"), (re.compile(r"\bpro\s?max(?=\d)"), "pro max "),
          (re.compile(r"\u0628\u0631\u0648\u0645\u0627\u0643\u0633"), "\u0628\u0631\u0648 \u0645\u0627\u0643\u0633"),  # بروماكس
          (re.compile(r"\biphone(?=[a-z])"), "iphone "), (re.compile(r"\b(pro|max|plus|mini)(?=(pro|max|plus|mini)\b)"), r"\1 ")]
# Arabic words glued to و / ب / ل / ال / لل / بال / وال: "للايفون", "وامازون", "بالايفون" -> the bare word
_STEMS = ("ايفون", "ايفونات", "امازون", "نون", "اير", "برو", "ماكس", "بلس", "ميني", "سامسونج", "جالاكسي", "شاومي", "ريدمي",
          "اوبو", "هواوي", "هونر", "ريلمي", "فيفو", "انفينكس")
_PREFIX = re.compile(r"^(?:و|ب|ف)?(?:ال|لل|ل)?(?=(%s)$)" % "|".join(_STEMS))


def _strip_prefix(t: str) -> str:
    if t in _STEMS or len(t) < 4:
        return t
    m = _PREFIX.match(t)
    return t[m.end():] if m and m.end() else t


def tokenize(s: str) -> list:
    s = normalise(s)
    for rx, rep in _GLUED:
        s = rx.sub(rep, s)
    return [_strip_prefix(t) for t in s.split()]
