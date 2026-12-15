"""The shared Decimal helpers (app/core/money.py) and the totals built on
them. Review 2026-12-09, finding 11: new code added floats and rounded the
result afterwards, which hides binary error instead of never making it."""

from __future__ import annotations

from decimal import Decimal

from app.core.money import ZERO, as_number, money, quantity, ratio, to_decimal


def test_a_float_is_read_as_the_number_the_person_typed() -> None:
    assert to_decimal(0.1) == Decimal("0.1")
    assert to_decimal(None) == ZERO
    assert sum((to_decimal(x) for x in (0.1, 0.2)), ZERO) == Decimal("0.3")
    assert 0.1 + 0.2 != 0.3, "the float sum these helpers exist to avoid"


def test_money_and_quantity_quantize_half_up_at_their_scales() -> None:
    assert money("2.675") == Decimal("2.68")
    assert money(-1.005) == Decimal("-1.01")
    assert quantity("0.00005") == Decimal("0.0001")
    assert quantity(3) == Decimal("3.0000")


def test_a_ratio_over_nothing_is_unknown_not_zero() -> None:
    assert ratio(1, 0) is None and ratio(1, None) is None
    assert ratio(1, 3) == Decimal("0.3333")
    assert ratio("0.12345", 1) == Decimal("0.1235")


def test_the_json_boundary_is_the_only_float() -> None:
    assert as_number(None) is None
    assert as_number(Decimal("0.30")) == 0.3
    assert as_number(sum((money(0.1) for _ in range(10)), ZERO)) == 1.0
