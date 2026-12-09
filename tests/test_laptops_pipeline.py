"""Laptops through Silver and Gold (1 Dec 2026): title parsing, and Gold kept apart from the phones.

    python -m pytest tests/test_laptops_pipeline.py                      (parsing only)
    RUN_SPARK_TESTS=1 python -m pytest tests/test_laptops_pipeline.py    (+ the Spark job)
"""
import os
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parent.parent))

from transform.cleaning import clean_product  # noqa: E402
from transform.laptops import parse_laptop_title  # noqa: E402

# real titles from Noon's Laptops category and Amazon.eg (1 Dec 2026) -> (brand, model, storage, condition)
CASES = [
    ("Lenovo IdeaPad Slim 3 15IRH8 (Upgraded Version) Laptop With 15.6-Inch FHD IPS Display, Core i5-13420H "
     "Processor/8GB RAM/512GB SSD/Intel UHD", ("Lenovo", "IdeaPad Core i5-13420H 8GB RAM", "512GB", "New")),
    ("HP Victus 15 fa2392TX Gaming Laptop Intel Core i7 13620H RTX 4050 6GB 16GB RAM 512GB SSD 15.6 FHD 144Hz",
     ("HP", "Victus Core i7-13620H RTX 4050 16GB RAM", "512GB", "New")),
    ("HP (Upgraded Version) Victus Laptop With 15.6-Inch FHD IPS 144Hz Display, AMD Ryzen 7 -7445HS Processor/16GB "
     "RAM/512GB SSD/6GB NVIDIA GeForce RTX 4050 Graphics", ("HP", "Victus Ryzen 7 7445HS RTX 4050 16GB RAM", "512GB", "New")),
    ("MSI Cyborg 15 Max C13WE Laptop - Intel Core i7-13620H , NVIDIA GeForce RTX 5050 8GB GDDR7 , 16GB DDR5 Ram , "
     "512GB NVMe Gen 4 SSD, 15.6\" FHD", ("MSI", "Cyborg Core i7-13620H RTX 5050 16GB RAM", "512GB", "New")),
    ("HP RENEWED - LAPTOP HP ZBOOK FURY 15 G7 - CPU INTEL CORE I7-10850H - RAM 32 GB DDR4 - HARD 512 GB SSD M.2 NVMe "
     "- VGA NVIDIA QUADRO T2000 4 GB DDR6", ("HP", "ZBook Core i7-10850H Quadro T2000 32GB RAM", "512GB", "Refurbished")),
    ("DELL (Upgraded Version) Latitude 7420 Laptop With 14-Inch FHD Display, Core i7-1185G7 Processer/16GB RAM/512GB "
     "SSD", ("Dell", "Latitude Core i7-1185G7 16GB RAM", "512GB", "New")),
    ("HP Envy 14-ES1013DX Laptop With 14-Inch Display, Core Ultra 5-120U Processor/8GB RAM/512GB SSD",
     ("HP", "Envy Core Ultra 5 120U 8GB RAM", "512GB", "New")),
    ("ASUS TUF Gaming F15 Laptop, Intel Core i7-13620H, 16GB DDR5 RAM, 1TB SSD, RTX 4060",
     ("ASUS", "TUF Core i7-13620H RTX 4060 16GB RAM", "1TB", "New")),
    ("ASUS Zenbook A16 Laptop with 16 Inch 3K / Snapdragon X2 Elite X2E94100 / 48 Gigabyte / 512 Gigabyte SSD",
     ("ASUS", "Zenbook Snapdragon X2 Elite 48GB RAM", "512GB", "New")),
    ("Apple MacBook Air MC6T4 | 13 Inch Display | Apple M4 Chip | 10-Core CPU 8-Core GPU | 16GB RAM | 256GB SSD",
     ("Apple", "MacBook Air 13 M4 16GB RAM", "256GB", "New")),
    ("Apple 13.6-inch MacBook Air MC7X4: Apple M2 chip with 8-core CPU and 8-core GPU, 16GB, 256GB - Midnight",
     ("Apple", "MacBook Air 13 M2 16GB RAM", "256GB", "New")),
    ("Apple MacBook Pro MX2X3 With 16.2 Inch Display, M4 Pro Chip 14-Core CPU 20-Core GPU | 24GB RAM | 512GB SSD",
     ("Apple", "MacBook Pro 16 M4 Pro 24GB RAM", "512GB", "New")),
    # quarantined in the first real run (1 Dec): no brand word, "Core™", new Intel names, Ryzen written "R9-",
    # "Gigabyte" as a size, "1 Tera SSD", the graphics card's memory next to the RAM
    ("TUF F16 [FX608JHR-RV057W] Intel i7-14650HX /16GB DDR5 /512GB SSD/RTX 5050 8GB DDR7 /FHD+ 144Hz 16-Inch",
     ("ASUS", "TUF Core i7-14650HX RTX 5050 16GB RAM", "512GB", "New")),
    ("Victus 15-fa2103ne Gaming Laptop, Intel Core 5 210H, 12GB RAM, 512GB SSD, RTX 3050 6GB",
     ("HP", "Victus Core 5 210H RTX 3050 12GB RAM", "512GB", "New")),
    ("ASUS Vivobook 15 X1504MA-BQL855W Intel® Core™ 5 Processor 320 1.5 GHz DDR5 8GB 512GB M.2 NVMe™",
     ("ASUS", "Vivobook Core 5 320 8GB RAM", "512GB", "New")),
    ("ASUS LAPTOP ASUS ROG Strix G16 G614PM-TS659W CPU R9-8940HX RAM 16GB 1TB SSD RTX 5060",
     ("ASUS", "ROG Ryzen 9 8940HX RTX 5060 16GB RAM", "1TB", "New")),
    ("GIGABYTE Gaming A16 Laptop With 16 Inch WUXGA Display, Intel Core i7-13620H Processor/16GB RAM DDR5/1TB SSD/8GB "
     "Nvidia GeForce RTX 4060", ("Gigabyte", "Core i7-13620H RTX 4060 16GB RAM", "1TB", "New")),
    ("ASUS TUF A16 / Intel Core i7-13700H / 16 GB RAM / 1 Tera SSD / NVIDIA GeForce RTX 4050",
     ("ASUS", "TUF Core i7-13700H RTX 4050 16GB RAM", "1TB", "New")),
    ("TUF Gaming A15 [FA506NCG-HN807W] AMD Ryzen™ 7 7445HS / DDR5 8GB/ 512GB SSD/RTX™ 3050 4GB DDR6 / WIN 11",
     ("ASUS", "TUF Ryzen 7 7445HS RTX 3050 8GB RAM", "512GB", "New")),
    ("Apple 2024 MacBook Pro Laptop with M4 Pro, 12-core CPU, 16-core GPU: Built for Apple Intelligence, 14.2-inch "
     "Liquid Retina XDR Display, 24GB Unified Memory, 512GB SSD Storage", ("Apple", "MacBook Pro 14 M4 Pro 24GB RAM", "512GB", "New")),
    ("Hb EliteBook 840 G7 Laptop, 14\" FHD, 10th Gen lntel Core i7-10810U up to 4.9GHz, 16GB DDR4 RAM, 512GB SSD (Renewed)",
     ("HP", "EliteBook Core i7-10810U 16GB RAM", "512GB", "Refurbished")),
]


@pytest.mark.parametrize("title, want", CASES)
def test_laptop_titles(title, want):
    got = parse_laptop_title(title)
    assert (got["brand"], got["model"], got["storage"], got["condition"]) == want


def test_same_laptop_from_both_stores_gets_the_same_attributes():
    """The two stores write the same machine differently; brand + model + storage must still be equal."""
    noon = parse_laptop_title("HP Victus 15 fa2392TX Gaming Laptop Intel Core i7 13620H RTX 4050 6GB 16GB RAM 512GB SSD")
    amazon = parse_laptop_title("HP Victus Gaming Laptop 15-fa2392TX, Intel Core i7-13620H, NVIDIA GeForce RTX 4050 "
                                "6GB, 16GB DDR4 RAM, 512GB SSD, 15.6 inch FHD 144Hz, Windows 11")
    assert [noon[k] for k in ("brand", "model", "storage_gb")] == [amazon[k] for k in ("brand", "model", "storage_gb")]


@pytest.mark.parametrize("title", ["7d Led Optical Usb Wired Gaming Mouse 3200 Dpi For Laptop Pc",
                                   "Portable Aluminum Laptop Stand Adjustable Foldable Laptop Riser"])
def test_accessories_in_noons_laptop_category_get_no_model(title):
    assert parse_laptop_title(title)["model"] is None


def test_same_specs_in_another_series_is_another_laptop():
    """1 Dec: an HP ProBook 4 and an HP OmniBook 5 Flip (Core 7 150U, 16GB, 512GB) were matched as one laptop."""
    probook = parse_laptop_title("HP ProBook 4 G1iR 16 Laptop, Intel Core 7 150U, 16GB RAM, 512GB SSD")
    omni_noon = parse_laptop_title("HP (Upgraded Version) OmniBook 5 Flip Personal Laptop With 14-Inch WUXGA Display, "
                                   "Core 7 150U Processor/16GB RAM/512GB SSD")
    omni_amazon = parse_laptop_title("HP OmniBook 5 Flip 14-fp0023dx, intel core 7 150U, 16GB RAM, 512GB SSD")
    assert probook["model"] != omni_noon["model"]
    assert omni_noon["model"] == omni_amazon["model"] == "OmniBook Core 7 150U 16GB RAM"


def test_no_processor_means_no_model():
    """Without the processor the laptop can't be compared: Silver quarantines it (missing_model)."""
    assert parse_laptop_title("Lenovo Laptop 15.6 inch 8GB RAM 512GB SSD Windows 11")["model"] is None


def test_clean_product_uses_the_laptop_parser_only_for_laptops():
    laptop = clean_product({"title": "Lenovo IdeaPad Slim 3 Core i5-13420H 8GB RAM 512GB SSD Arctic Grey",
                            "price": "EGP 32,999", "category": "laptops", "source": "noon",
                            "url": "https://www.noon.com/egypt-en/x/N1/p/"})
    assert (laptop["category"], laptop["model"], laptop["storage_gb"], laptop["version"]) == \
        ("laptops", "IdeaPad Core i5-13420H 8GB RAM", 512, "Ideapad Slim 3")
    phone = clean_product({"title": "Samsung Galaxy A56 5G 8GB RAM 256GB", "price": "EGP 20,000",
                           "category": "mobiles", "source": "noon", "url": "https://www.noon.com/egypt-en/x/N2/p/"})
    assert (phone["model"], phone["storage_gb"]) == ("Galaxy A56", 256)


def test_gold_namespace_keeps_phones_where_the_site_reads():
    pytest.importorskip("pyspark")
    from spark_jobs.gold_writer import gold_namespace
    assert gold_namespace("mobiles") == "gold"
    assert gold_namespace(None) == "gold"
    assert gold_namespace("laptops") == "gold_laptops"


# ---------------------------------------------------------------- Spark
spark_only = pytest.mark.skipif(os.getenv("RUN_SPARK_TESTS") != "1", reason="Spark tests are off - RUN_SPARK_TESTS=1")

SCHEMA = ("source string, category string, source_product_id string, brand string, model string, "
          "storage_gb int, color string, condition string, price decimal(12,2), currency string, "
          "rating double, stock_status string, url string, image_url string, dt date")
D = date(2026, 12, 1)


def row(source, pid, model, gb, price):
    return (source, "laptops", pid, "HP", model, gb, None, "New", Decimal(price), "EGP", None, "unknown",
            f"https://{source}.example/{pid}", None, D)


@spark_only
def test_laptops_gold_has_the_serving_tables_and_no_phone_only_insights(tmp_path):
    pytest.importorskip("pyspark")
    from pyspark.sql import SparkSession
    from spark_jobs.silver_to_gold import process
    spark = (SparkSession.builder.master("local[1]").config("spark.sql.session.timeZone", "UTC")
             .config("spark.ui.enabled", "false").getOrCreate())
    rows = [row("amazon", "B0LAP1", "Core i7-13620H RTX 4050 16GB RAM", 512, "55999"),
            row("noon", "N0LAP1", "Core i7-13620H RTX 4050 16GB RAM", 512, "54500"),
            row("noon", "N0LAP2", "Core i5-13420H 8GB RAM", 512, "29999")]
    assert process(spark, spark.createDataFrame(rows, SCHEMA), run_id="r1", local_output=str(tmp_path),
                   category="laptops") == 0
    comp = spark.read.parquet(f"{tmp_path}/v_price_comparison").collect()
    assert len(comp) == 1 and comp[0]["cheapest_platform"] == "noon" and comp[0]["saving"] == Decimal("1499.00")
    assert spark.read.parquet(f"{tmp_path}/v_latest_prices").count() == 3
    for phone_only in ("v_generation_index", "v_storage_ladder", "v_color_premium", "v_price_bands"):
        assert not (tmp_path / phone_only).exists(), phone_only
    assert (tmp_path / "v_brand_summary").exists() and (tmp_path / "v_market_daily").exists()
