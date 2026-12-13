from datetime import date
from decimal import Decimal

import pytest

from app.llm.pricing import CHEAP_MODEL, MODEL_BY_TIER, PRICES, STRONG_MODEL, cost_usd


def test_cost_adds_input_and_output_prices():
    assert cost_usd(CHEAP_MODEL, 1000, 200, date(2026, 12, 13)) == Decimal("0.0008")


@pytest.mark.parametrize(
    ("day", "expected"),
    [(date(2026, 12, 31), Decimal("4.50")), (date(2027, 1, 1), Decimal("9.00"))],
)
def test_announced_price_change_applies_from_its_date(day, expected):
    assert cost_usd(STRONG_MODEL, 1_000_000, 1_000_000, day) == expected


def test_unknown_model_is_rejected():
    with pytest.raises(ValueError):
        cost_usd("other-model", 1, 1, date(2026, 12, 13))


def test_every_tier_has_a_price():
    assert set(MODEL_BY_TIER.values()) <= set(PRICES)
