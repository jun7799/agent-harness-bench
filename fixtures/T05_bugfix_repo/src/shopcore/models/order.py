from dataclasses import dataclass, field
from enum import Enum


class OrderStatus(str, Enum):
    PENDING = "PENDING"
    PAID = "PAID"
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


@dataclass
class OrderItem:
    product_id: str
    quantity: int
    unit_price_cents: int

    @property
    def subtotal_cents(self) -> int:
        return self.quantity * self.unit_price_cents


@dataclass
class Order:
    order_id: str
    user_id: str
    items: list[OrderItem]
    total_cents: int
    created_at: str  # ISO-8601 UTC timestamp, e.g. "2026-06-01T18:30:00Z"
    status: OrderStatus = OrderStatus.PENDING
    version: int = 1
    discount_cents: int = 0
    shipping_cents: int = 0
    history: list[str] = field(default_factory=list)
