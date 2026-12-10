from dataclasses import dataclass


@dataclass
class Coupon:
    code: str
    discount_type: str  # "percent" | "fixed"
    value: int  # percent (1-100) or fixed cents
    min_order_cents: int = 0
    max_uses: int = 100
    used_count: int = 0
    expires_at: str = "2099-12-31T23:59:59Z"
    active: bool = True
