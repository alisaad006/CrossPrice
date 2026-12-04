"""Laptops in Bronze (1 Dec 2026): the Amazon laptop filter and picking targets by category."""
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))

from config.scrape_targets import AMAZON_TARGETS, NOON_TARGETS, pick  # noqa: E402
from scrapers.amazon_scraper import is_laptop_title, is_relevant_title  # noqa: E402

LAPTOPS = [
    "Lenovo IdeaPad Slim 3 Intel Core i5-13420H, 16GB RAM, 512GB SSD, 15.6 Inch FHD, Windows 11",
    "Apple New 2026 MacBook Air MDHE4 13 Inch Display | M5 Air 10-Core CPU 8-Core GPU | 16GB RAM | 512GB SSD | macOS",
    "HP OmniBook X Flip 2-in-1 Laptop, 14\" 2K Touchscreen, Intel Core Ultra 5 226V, 16GB LPDDR5x RAM, 512GB SSD",
    "ASUS TUF Gaming F15 Laptop, Intel Core i7-13620H, 16GB DDR5 RAM, 1TB SSD, RTX 4060",
    "Acer Aspire 5 A515-58M Laptop Core i5 13th 8GB Ram 512GB SSD",
    "لابتوب لينوفو ايديا باد Intel Core i5 ذاكرة 8GB RAM و 512GB SSD",
]
NOT_LAPTOPS = [
    "Laptop Backpack 15.6 inch Water Resistant",
    "65W USB-C Laptop Charger for Dell Latitude 7410",
    "Crucial 16GB DDR4 3200MHz SODIMM Laptop Memory",
    "Samsung 990 PRO 1TB NVMe internal SSD",
    "Laptop Stand Aluminium Adjustable",
    "V2COM S2 Portable Laptop Screen Extender",
]


@pytest.mark.parametrize("title", LAPTOPS)
def test_laptops_are_kept(title):
    assert is_laptop_title(title)
    assert is_relevant_title(title, category="laptops")


@pytest.mark.parametrize("title", NOT_LAPTOPS)
def test_laptop_accessories_are_dropped(title):
    assert not is_laptop_title(title)


def test_phones_keep_their_own_filter():
    assert is_relevant_title("Samsung Galaxy A56 5G Dual SIM 8GB RAM 256GB", brands=["Samsung"], category="mobiles")
    assert not is_relevant_title("Lenovo IdeaPad 3 16GB RAM 512GB SSD", brands=["Samsung"], category="mobiles")


def test_daily_run_has_phones_first_then_laptops():
    # 2 Dec 2026: laptops are daily; phones stay first so a slow laptop scrape never delays them
    assert [t["category"] for t in pick(AMAZON_TARGETS)] == ["mobiles", "laptops"]
    assert [t["category"] for t in pick(NOON_TARGETS)] == ["mobiles", "laptops"]
    assert [t["category"] for t in pick(AMAZON_TARGETS, "laptops")] == ["laptops"]
    assert [t["category"] for t in pick(NOON_TARGETS, "laptops")] == ["laptops"]
    assert pick(NOON_TARGETS, "tablets") == []


# ---------------------------------------------------------------- v3.19.0 parser fixes (full test, 3 Dec 2026)
@pytest.mark.parametrize("title,brand,model,condition", [
    ("Lenovo LOQ Gaming Laptop, Intel Core i5-12450HX, NVIDIA GeForce RTX 4050 6GB RAM, 16GB DDR5 RAM, 512GB SSD",
     "Lenovo", "LOQ Core i5-12450HX RTX 4050 16GB RAM", "New"),                    # 6GB is the graphics card's
    ("HP Victus Core i7 3050 RTX 4GB, 16GB RAM 512GB SSD", "HP", "Victus Core i7 RTX 3050 16GB RAM", "New"),
    ("ASUS ExpertBook B1 i7-85120D 16GB RAM 512GB SSD", "ASUS", "ExpertBook Core i7 16GB RAM", "New"),
    ("HP Latitude 5420 Core i5-1145G7 8GB RAM 256GB SSD", "Dell", "Latitude Core i5-1145G7 8GB RAM", "New"),
    ("Dell OptiPlex Core i5-8500 8GB RAM 256GB SSD", "Dell", "Core i5-8500 8GB RAM", "Refurbished"),
    ("Dell Latitude E6320 Core i5-2520M 4GB RAM 320GB HDD", "Dell", "Latitude Core i5-2520M 4GB RAM", "Refurbished"),
])
def test_parser_fixes_v319(title, brand, model, condition):
    from transform.laptops import parse_laptop_title
    d = parse_laptop_title(title)
    assert (d["brand"], d["model"], d["condition"]) == (brand, model, condition)
