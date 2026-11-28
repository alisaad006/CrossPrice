"""Silver quality gate, checked for each store on its own.

Two numbers per store:
  error rate     quarantined listings that HAVE a price but are broken (no model, no storage, price out
                 of range ...), out of the listings that have a price. Limit: MAX_QUARANTINE_RATE (0.2).
  no-price rate  listings with no price at all, out of all the store's listings. A card without a price
                 is a phone that is not for sale right now (Amazon shows many of these), so it is not
                 counted as broken data. But when most cards have no price, the scraper's price selector
                 is probably broken. Limit: MAX_NO_PRICE_RATE (0.5).

A store passes when both numbers are within their limits. Only the stores that pass are written to
silver.products. Run status: "ok" (every store passed), "partial" (some stores passed) or
"failed_quality" (none passed).
"""

from dataclasses import dataclass, field


@dataclass
class StoreCheck:
    source: str
    cleaned: int
    quarantined: int
    no_price: int
    error_rate: float
    no_price_rate: float
    passed: bool


@dataclass
class GateResult:
    status: str
    stores: list = field(default_factory=list)

    @property
    def passed(self) -> list:
        return [s.source for s in self.stores if s.passed]

    @property
    def failed(self) -> list:
        return [s.source for s in self.stores if not s.passed]


def check_store(source: str, cleaned: int, quarantined: int, no_price: int,
                max_rate: float, max_no_price_rate: float) -> StoreCheck:
    """`no_price` is the quarantined rows whose reasons include missing_price (they are part of `quarantined`)."""
    priced = cleaned - no_price
    broken = quarantined - no_price
    error_rate = broken / priced if priced else 0.0
    no_price_rate = no_price / cleaned if cleaned else 0.0
    passed = cleaned > 0 and priced > 0 and error_rate <= max_rate and no_price_rate <= max_no_price_rate
    return StoreCheck(source, cleaned, quarantined, no_price, round(error_rate, 4), round(no_price_rate, 4), passed)


def run_gate(per_store: dict, max_rate: float, max_no_price_rate: float) -> GateResult:
    """per_store: {source: {"cleaned": n, "quarantine": n, "no_price": n}}."""
    stores = [check_store(src, c.get("cleaned", 0), c.get("quarantine", 0), c.get("no_price", 0),
                          max_rate, max_no_price_rate)
              for src, c in sorted(per_store.items())]
    passed = sum(s.passed for s in stores)
    status = "ok" if stores and passed == len(stores) else ("partial" if passed else "failed_quality")
    return GateResult(status, stores)
