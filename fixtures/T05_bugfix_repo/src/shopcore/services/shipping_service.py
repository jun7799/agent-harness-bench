"""Shipping fee estimation service."""

from shopcore.config import DEFAULT_CONFIG, ShopConfig
from shopcore.models import User


class ShippingService:
    def __init__(self, config: ShopConfig = DEFAULT_CONFIG) -> None:
        self.config = config

    def estimate_shipping_cents(self, subtotal_cents: int, user: User | None = None) -> int:
        if user is not None and user.is_vip():
            return 0
        if subtotal_cents >= self.config.free_shipping_threshold_cents:
            return 0
        return self.config.flat_shipping_fee_cents
