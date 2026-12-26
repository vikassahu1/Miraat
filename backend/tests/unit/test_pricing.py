from datetime import date
from decimal import Decimal

import pytest

from app.llm.pricing import CHEAP_MODEL, MODEL_BY_TIER, PRICES, Price, cost_usd


def test_cost_adds_input_and_output_prices():
    assert cost_usd(CHEAP_MODEL, 1000, 200, date(2026, 12, 13)) == Decimal("0.0008")


@pytest.mark.parametrize(
    ("day", "expected"),
    [(date(2026, 12, 31), Decimal("4.50")), (date(2027, 1, 1), Decimal("9.00"))],
)
def test_announced_price_change_applies_from_its_date(monkeypatch, day, expected):
    prices = (
        Price(Decimal("0.75"), Decimal("3.75"), date(2026, 9, 2)),
        Price(Decimal("1.50"), Decimal("7.50"), date(2027, 1, 1)),
    )
    monkeypatch.setitem(PRICES, "changing-model", prices)

    assert cost_usd("changing-model", 1_000_000, 1_000_000, day) == expected


def test_unknown_model_is_rejected():
    with pytest.raises(ValueError):
        cost_usd("other-model", 1, 1, date(2026, 12, 13))


def test_every_tier_has_a_price():
    assert set(MODEL_BY_TIER.values()) <= set(PRICES)
