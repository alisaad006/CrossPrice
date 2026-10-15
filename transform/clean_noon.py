import json
import re
from pathlib import Path

# Input: original scraped Noon data
INPUT_FILE = r"D:/Downloads/noon.json"
OUTPUT_FILE = "C:/Users/hp/Desktop/noon_cleaned.json"


def extract_product_fields(title):
    """Extract brand, model, storage, color, SIM type, and version from title."""
    title = title or ""
    brand = "Apple" if "apple" in title.lower() or "iphone" in title.lower() else "none"

    # Model
    model_match = re.search(
        r"\biPhone\s*(Air|18|17|16|15|14|13)?\s*(Pro\s*Max|Pro|Plus|e)?",
        title, re.I
    )
    model = "none"
    if model_match:
        generation = model_match.group(1) or ""
        suffix = model_match.group(2) or ""
        model = "iPhone " + generation.strip()
        if suffix:
            model += " " + re.sub(r"\s+", " ", suffix.strip())
        model = re.sub(r"\s+", " ", model).strip()
        if model.endswith(" e"):
            model = model[:-2]

    storage_match = re.search(r"\b(1|2)\s*TB\b|\b(64|128|256|512)\s*GB\b", title, re.I)
    storage = "none"
    if storage_match:
        storage = re.sub(r"\s+", "", storage_match.group(0)).upper()

    colors = [
        "Cosmic Orange", "Deep Blue", "Mist Blue", "Light Gold",
        "Ultramarine", "Midnight", "Space Black", "Silver", "White",
        "Black", "Blue", "Pink", "Green", "Teal", "Lavender",
        "Sage", "Burgundy", "Glacier"
    ]
    color = "none"
    for candidate in sorted(colors, key=len, reverse=True):
        if re.search(r"\b" + re.escape(candidate) + r"\b", title, re.I):
            color = candidate
            break

    lower_title = title.lower()
    if "esim only" in lower_title or "e-sim only" in lower_title:
        sim_type = "eSIM only"
    elif re.search(r"nano\s*sim\s*(?:\+|&|and)\s*e\s*[- ]?sim", lower_title):
        sim_type = "Nano SIM + eSIM"
    elif "nano sim" in lower_title:
        sim_type = "Nano SIM"
    elif "e-sim" in lower_title or "esim" in lower_title:
        sim_type = "eSIM"
    else:
        sim_type = "none"

    if "middle east version" in lower_title:
        version = "Middle East Version"
    elif "international version" in lower_title or "international specs" in lower_title:
        version = "International Version"
    else:
        version = "none"

    return brand, model, storage, color, sim_type, version


def clean_product(product):
    title = str(product.get("title", ""))
    brand, model, storage, color, sim_type, version = extract_product_fields(title)

    return {
        "price": product.get("price"),
        "currency": product.get("currency"),
        "url": product.get("url"),
        "source": product.get("source"),
        "scraped_at": product.get("scraped_at"),
        "availability": product.get("availability"),
        "rating": product.get("rating"),
        "image_url": product.get("image_url"),
        "brand": brand,
        "model": model,
        "storage": storage,
        "color": color,
        "quality_flags": [],
        "sim_type": sim_type,
        "version": version,
    }


def main():
    input_path = Path(INPUT_FILE)
    if not input_path.exists():
        raise FileNotFoundError(
            f"Input file not found: {input_path.resolve()}\n"
            "Change INPUT_FILE to the location of your original Noon JSON."
        )

    with input_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError("Expected a JSON list of products.")

    cleaned_data = [clean_product(item) for item in data]

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(cleaned_data, file, ensure_ascii=False, indent=2)

    print(f"Processed {len(cleaned_data)} Noon products.")
    print(f"Output saved to: {Path(OUTPUT_FILE).resolve()}")


if __name__ == "__main__":
    main()
