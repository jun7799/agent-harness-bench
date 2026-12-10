"""Coupon validation and discount computation service."""

from shopcore.exceptions import CouponError
from shopcore.models import Coupon
from shopcore.storage import MemoryDB
from shopcore.utils import apply_percentage_discount, parse_utc_iso


class CouponService:
    def __init__(self, db: MemoryDB) -> None:
        self.db = db

    def register_coupon(self, coupon: Coupon) -> Coupon:
        self.db.save_coupon(coupon)
        return coupon

    def calculate_discount(self, code: str, subtotal_cents: int, now_utc_iso: str) -> int:
        coupon = self.db.get_coupon(code)
        if coupon is None or not coupon.active:
            raise CouponError(f"Coupon unavailable: {code}")
        if coupon.used_count >= coupon.max_uses:
            raise CouponError(f"Coupon usage limit reached: {code}")
        if parse_utc_iso(now_utc_iso) > parse_utc_iso(coupon.expires_at):
            raise CouponError(f"Coupon expired: {code}")
        if subtotal_cents < coupon.min_order_cents:
            raise CouponError(f"Order subtotal below minimum for coupon: {code}")

        if coupon.discount_type == "percent":
            discount = apply_percentage_discount(subtotal_cents, coupon.value)
        elif coupon.discount_type == "fixed":
            discount = min(coupon.value, subtotal_cents)
        else:
            raise CouponError(f"Unknown discount type: {coupon.discount_type}")
        return discount

    def redeem(self, code: str, subtotal_cents: int, now_utc_iso: str) -> int:
        discount = self.calculate_discount(code, subtotal_cents, now_utc_iso)
        coupon = self.db.get_coupon(code)
        assert coupon is not None
        coupon.used_count += 1
        self.db.save_coupon(coupon)
        return discount
