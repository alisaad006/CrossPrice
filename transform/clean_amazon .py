import json
import re
from pathlib import Path
from datetime import datetime

# Input: original scraped Amazon data
INPUT_FILE = r"D:/Downloads/amazon.json"
OUTPUT_FILE = "C:/Users/hp/Desktop/amazon_cleaned.json"


def format_price(value):
    """Convert numeric prices to comma-formatted strings."""
    if value is None or value == "":
        return value
    try:
        return f"{float(str(value).replace(',', '')):,.0f}"
    except (ValueError, TypeError):
        return value


def format_scraped_at(value):
    """Format timestamp as YYYY-MM-DD HH:MM:SS."""
    if not isinstance(value, str):
        return value
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.strftime("%Y-%m-%d %H:%M:%S")
    except ValueError:
        return value


def extract_product_fields(title):
    """Extract brand, model, storage, and color from the product title."""
    title = title or ""
    brand = "Apple" if "apple" in title.lower() or "iphone" in title.lower() else "none"

    # Model
    model_match = re.search(r"\biPhone\s*(Air|18|17|16|15|14|13)?\s*(Pro\s*Max|Pro|Plus|e)?", title, re.I)
    model = "none"
    if model_match:
        generation = model_match.group(1) or ""
        suffix = model_match.group(2) or ""
        model = "iPhone " + generation.strip()
        if suffix:
            model += " " + re.sub(r"\s+", " ", suffix.strip())
        model = re.sub(r"\s+", " ", model).strip()
        # "iPhone e" is not a valid model label
        if model.endswith(" e"):
            model = model[:-2]

    # Storage: prefer the capacity following the model, otherwise any capacity.
    storage_match = re.search(r"\b(1|2)\s*TB\b|\b(64|128|256|512)\s*GB\b", title, re.I)
    storage = "none"
    if storage_match:
        storage = re.sub(r"\s+", "", storage_match.group(0)).upper()

    # Color: known Apple iPhone colors, including multi-word names.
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

    return brand, model, storage, color


def clean_product(product):
    title = str(product.get("title", ""))
    brand, model, storage, color = extract_product_fields(title)

    # Flag likely title noise; this rule matches the noisy title in the provided
    # Amazon_Final.json example. Review/adjust if your labeling rules differ.
    quality_flags = []
    if any(token in title.lower() for token in ["tax paid but", "8 or more", "max 2 at a time"]):
        quality_flags.append("title_may_contain_scraping_noise")

    return {
        "price": format_price(product.get("price")),
        "currency": product.get("currency"),
        "url": product.get("url"),
        "source": product.get("source"),
        "scraped_at": format_scraped_at(product.get("scraped_at")),
        "availability": (
            "In Stock" if str(product.get("availability", "")).strip().lower() == "in stock"
            else product.get("availability")
        ),
        "rating": product.get("rating"),
        "image_url": product.get("image_url"),
        "brand": brand,
        "model": model,
        "storage": storage,
        "color": color,
        "quality_flags": quality_flags,
        "sim_type": "none",
        "version": "none",
    }


def main():
    input_path = Path(INPUT_FILE)
    if not input_path.exists():
        raise FileNotFoundError(
            f"Input file not found: {input_path.resolve()}\n"
            "Change INPUT_FILE to the location of your original Amazon JSON."
        )

    with input_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError("Expected a JSON list of products.")

    cleaned_data = [clean_product(item) for item in data]

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        json.dump(cleaned_data, file, ensure_ascii=False, indent=2)

    print(f"Processed {len(cleaned_data)} Amazon products.")
    print(f"Output saved to: {Path(OUTPUT_FILE).resolve()}")


if __name__ == "__main__":
    main()
