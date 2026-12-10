"""Global configuration defaults for ShopCore."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ShopConfig:
    default_currency: str = "CNY"
    default_tz_offset_hours: int = 8
    cache_ttl_seconds: float = 300.0
    cache_namespace: str = "shopcore_v1"
    max_items_per_order: int = 50
    free_shipping_threshold_cents: int = 9900
    flat_shipping_fee_cents: int = 1200


DEFAULT_CONFIG = ShopConfig()
