"""Model ids and their paid-tier prices, updated by hand from the source page."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

ModelTier = Literal["cheap", "strong"]

CHEAP_MODEL = "gemini-3.5-flash-lite"
STRONG_MODEL = "gemini-3.8-flash"
MODEL_BY_TIER: dict[ModelTier, str] = {"cheap": CHEAP_MODEL, "strong": STRONG_MODEL}

SOURCE_URL = "https://ai.google.dev/gemini-api/docs/pricing"


@dataclass(frozen=True)
class Price:
    input_usd_per_mtok: Decimal
    output_usd_per_mtok: Decimal
    effective_date: date
    source_url: str = SOURCE_URL


# Oldest first, so an announced price change is applied on its day.
PRICES: dict[str, tuple[Price, ...]] = {
    CHEAP_MODEL: (Price(Decimal("0.30"), Decimal("2.50"), date(2026, 7, 21)),),
    STRONG_MODEL: (
        Price(Decimal("0.75"), Decimal("3.75"), date(2026, 9, 2)),
        Price(Decimal("1.50"), Decimal("7.50"), date(2027, 1, 1)),
    ),
}


def cost_usd(model: str, tokens_in: int, tokens_out: int, on: date) -> Decimal:
    current = [price for price in PRICES.get(model, ()) if price.effective_date <= on]
    if not current:
        raise ValueError(f"no price for model {model!r} on {on}")
    price = current[-1]
    total = tokens_in * price.input_usd_per_mtok + tokens_out * price.output_usd_per_mtok
    return total / 1_000_000
