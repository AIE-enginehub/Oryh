"""Money, quantities and ratios as Decimal, at the scales the columns keep.

Arithmetic on stored figures happens in `Decimal`; a float appears only at the
JSON boundary (`as_number`), because the API's response models carry numbers.
Adding floats and rounding afterwards (`round(a + b, 4)`) hides the binary
error instead of never making it, and two call sites that round differently
disagree by a cent.

Money columns are `Numeric(…, 2)` and quantity columns `Numeric(…, 4)`, so
the helpers quantize to those scales. A float input is read through its
shortest repr (0.1, not 0.1000000000000000055…), which is what the person
typed. Older modules keep their own `CENT` constants for now (review
2026-11-12, finding 9); new code uses these.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0")
CENT = Decimal("0.01")
QUANTITY_UNIT = Decimal("0.0001")
RATIO_UNIT = Decimal("0.0001")


def to_decimal(value) -> Decimal:
    """Any stored or stated number as a Decimal; None is zero."""
    if value is None:
        return ZERO
    if isinstance(value, Decimal):
        return value
    if isinstance(value, float):
        return Decimal(repr(value))
    return Decimal(str(value))


def money(value) -> Decimal:
    """An amount at the cent."""
    return to_decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)


def quantity(value) -> Decimal:
    """A quantity at the four places quantity columns keep."""
    return to_decimal(value).quantize(QUANTITY_UNIT, rounding=ROUND_HALF_UP)


def ratio(numerator, denominator) -> Decimal | None:
    """numerator / denominator at four places, or None when the denominator
    is zero or absent: a ratio over nothing is not zero, it is unknown."""
    if denominator is None:
        return None
    bottom = to_decimal(denominator)
    if bottom == 0:
        return None
    return (to_decimal(numerator) / bottom).quantize(RATIO_UNIT, rounding=ROUND_HALF_UP)


def as_number(value) -> float | None:
    """The JSON boundary: a Decimal (or stored Numeric) as the float the
    response model carries; None stays None."""
    if value is None:
        return None
    return float(to_decimal(value))
