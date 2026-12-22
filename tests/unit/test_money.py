from decimal import Decimal

import pytest

from domain.money import to_money


def test_nfr01_to_money_accepts_decimal_string_and_quantizes_to_cents():
    assert to_money("19.99") == Decimal("19.99")
    assert to_money("2.005") == Decimal("2.01")


def test_nfr01_to_money_rejects_float():
    with pytest.raises(TypeError):
        to_money(19.99)
