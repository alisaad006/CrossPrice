import pytest
from bs4 import BeautifulSoup

from scrapers.errors import ScrapeIncomplete
from scrapers.sources.amazon_scraper import (
    is_iphone_title,
    parse_number,
    parse_page,
    parse_product,
    parse_rating,
)


def card(asin, title, price="EGP 49,999.00", rating="4.5 out of 5 stars"):
    return BeautifulSoup(
        f"""
        <div data-component-type="s-search-result" data-asin="{asin}">
          <h2><a href="/dp/{asin}"><span>{title}</span></a></h2>
          <span class="a-price"><span class="a-offscreen">{price}</span></span>
          <span aria-label="{rating}"></span>
          <img class="s-image" src="https://example.com/{asin}.jpg">
        </div>
        """,
        "html.parser",
    ).div


def test_parse_number_handles_currency_and_separators():
    assert parse_number("EGP 49,999.00") == 49999.0
    assert parse_number("49,999.00 جنيه") == 49999.0
    assert parse_number("١٢٣٤٥") == 12345.0
    assert parse_number(None) is None
    assert parse_number("no price here") is None


def test_parse_rating_only_accepts_a_real_rating():
    assert parse_rating("4.5 out of 5 stars") == 4.5
    assert parse_rating("٤٫٥ من ٥") == 4.5
    assert parse_rating("1,234") is None


def test_is_iphone_title_rejects_accessories_and_other_products():
    assert is_iphone_title("Apple iPhone 15 128GB Black")
    assert not is_iphone_title("iPhone 15 silicone case")
    assert not is_iphone_title("Joyroom Privacy Glass iPhone 16 Pro Max")
    assert not is_iphone_title("Samsung Galaxy S24")


def test_parse_product_extracts_runner_fields():
    product = parse_product(card("B0TEST0001", "Apple iPhone 15 128GB Black"))

    assert product["item_id"] == "B0TEST0001"
    assert product["title"] == "Apple iPhone 15 128GB Black"
    assert product["price"] == 49999.0
    assert product["currency"] == "EGP"
    assert product["rating"] == 4.5
    assert product["url"] == "https://www.amazon.eg/dp/B0TEST0001"


def test_parse_product_ignores_struck_through_list_price():
    soup = BeautifulSoup(
        """
        <div data-component-type="s-search-result" data-asin="B0TEST0003">
          <h2><a href="/dp/B0TEST0003"><span>Apple iPhone 15 128GB Black</span></a></h2>
          <span class="a-price a-text-price">
            <span class="a-offscreen">EGP 72,900.00</span>
          </span>
        </div>
        """,
        "html.parser",
    )

    product = parse_product(soup.div)

    assert product["price"] is None
    assert product["currency"] is None


def test_parse_page_fails_when_no_result_cards_are_present():
    with pytest.raises(ScrapeIncomplete):
        parse_page("<html><body><p>robot check</p></body></html>")


def test_parse_page_returns_only_matching_products():
    html = f"""
    <html><body>
      {card("B0TEST0001", "Apple iPhone 15 128GB Black")}
      {card("B0TEST0002", "iPhone 15 clear case")}
    </body></html>
    """
    products, _ = parse_page(html)

    assert [p["item_id"] for p in products] == ["B0TEST0001"]
