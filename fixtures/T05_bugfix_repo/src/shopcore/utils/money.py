"""Integer-cent currency arithmetic helpers."""

from decimal import Decimal, ROUND_HALF_UP

from shopcore.exceptions import ValidationError


def major_to_cents(amount: str | float | Decimal) -> int:
    dec = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if dec < 0:
        raise ValidationError("Monetary amount cannot be negative")
    return int(dec * 100)


def cents_to_major(cents: int) -> Decimal:
    return (Decimal(cents) / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def apply_percentage_discount(amount_cents: int, percent: int) -> int:
    if not (0 <= percent <= 100):
        raise ValidationError("Discount percent must be between 0 and 100")
    discount = (Decimal(amount_cents) * Decimal(percent) / Decimal(100)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    return int(discount)
