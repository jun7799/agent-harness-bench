import unittest
import _bootstrap  # noqa: F401

from shopcore.exceptions import CouponError
from shopcore.models import Coupon
from shopcore.services import CouponService
from shopcore.storage import MemoryDB


class TestCouponService(unittest.TestCase):
    def setUp(self) -> None:
        self.db = MemoryDB()
        self.coupons = CouponService(self.db)

    def test_percent_coupon_redeem(self) -> None:
        self.coupons.register_coupon(
            Coupon(code="SAVE20", discount_type="percent", value=20, min_order_cents=5000)
        )
        disc = self.coupons.redeem("SAVE20", 10000, "2026-06-01T10:00:00Z")
        self.assertEqual(disc, 2000)
        self.assertEqual(self.db.get_coupon("SAVE20").used_count, 1)

    def test_expired_coupon_rejected(self) -> None:
        self.coupons.register_coupon(
            Coupon(
                code="OLD",
                discount_type="fixed",
                value=500,
                expires_at="2025-01-01T00:00:00Z",
            )
        )
        with self.assertRaises(CouponError):
            self.coupons.calculate_discount("OLD", 5000, "2026-06-01T10:00:00Z")
