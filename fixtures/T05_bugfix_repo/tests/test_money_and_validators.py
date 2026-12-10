import unittest
from decimal import Decimal
import _bootstrap  # noqa: F401

from shopcore.exceptions import ValidationError
from shopcore.utils import (
    apply_percentage_discount,
    cents_to_major,
    format_currency,
    major_to_cents,
    validate_email,
    validate_positive_int,
)


class TestMoneyAndValidators(unittest.TestCase):
    def test_money_conversions(self) -> None:
        self.assertEqual(major_to_cents("19.99"), 1999)
        self.assertEqual(cents_to_major(1999), Decimal("19.99"))
        self.assertEqual(apply_percentage_discount(10000, 15), 1500)
        self.assertEqual(format_currency(1999, "CNY"), "¥19.99")

    def test_validators(self) -> None:
        self.assertEqual(validate_email("  User@Example.COM "), "user@example.com")
        with self.assertRaises(ValidationError):
            validate_email("invalid-email")
        self.assertEqual(validate_positive_int(5), 5)
        with self.assertRaises(ValidationError):
            validate_positive_int(0)
