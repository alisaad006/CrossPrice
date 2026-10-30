import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from transform.cleaning import clean_price, clean_rating, parse_title

def test_clean_price():
    assert clean_price("45,999") == 45999.0
    assert clean_price("EGP 49,999.00") is None 
    assert clean_price(None) is None
    assert clean_price("") is None

def test_clean_rating():
    assert clean_rating("4.5") == 4.5
    assert clean_rating(6.0) is None 
    assert clean_rating(None) is None

def test_parse_title_iphone15():
    result = parse_title("Apple iPhone 15 Pro Max 256GB Black")
    assert result["brand"] == "Apple"
    assert result["model"] == "iPhone 15 Pro Max"
    assert result["storage"] == "256GB"
    assert result["color"] == "Black"

if __name__ == "__main__":
    test_clean_price()
    test_clean_rating()
    test_parse_title_iphone15()
    print("All cleaning tests passed successfully!")
