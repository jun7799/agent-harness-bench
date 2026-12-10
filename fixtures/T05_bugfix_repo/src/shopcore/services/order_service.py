"""Order creation and lifecycle management service."""

from typing import Optional

from shopcore.exceptions import (
    InsufficientStockError,
    NotFoundError,
    ValidationError,
)
from shopcore.models import Order, OrderItem, OrderStatus
from shopcore.storage import AuditStore, MemoryDB
from shopcore.utils import generate_id


class OrderService:
    def __init__(self, db: MemoryDB, audit: AuditStore | None = None) -> None:
        self.db = db
        self.audit = audit

    def create_order(
        self,
        user_id: str,
        line_items: list[tuple[str, int]],
        created_at: str,
        discount_cents: int = 0,
        shipping_cents: int = 0,
        order_id: Optional[str] = None,
    ) -> Order:
        if not line_items:
            raise ValidationError("Order must contain at least one item")
        items: list[OrderItem] = []
        subtotal = 0
        for product_id, qty in line_items:
            if qty <= 0:
                raise ValidationError("Item quantity must be positive")
            product = self.db.get_product(product_id)
            if product is None:
                raise NotFoundError(f"Product not found: {product_id}")
            if product.stock < qty:
                raise InsufficientStockError(f"Insufficient stock for {product_id}")
            items.append(
                OrderItem(
                    product_id=product_id,
                    quantity=qty,
                    unit_price_cents=product.price_cents,
                )
            )
            subtotal += product.price_cents * qty

        for item in items:
            product = self.db.get_product(item.product_id)
            assert product is not None
            product.stock -= item.quantity
            self.db.save_product(product)

        total_cents = max(0, subtotal - discount_cents + shipping_cents)
        oid = order_id or generate_id("ord")
        order = Order(
            order_id=oid,
            user_id=user_id,
            items=items,
            total_cents=total_cents,
            created_at=created_at,
            status=OrderStatus.PENDING,
            version=1,
            discount_cents=discount_cents,
            shipping_cents=shipping_cents,
            history=[OrderStatus.PENDING.value],
        )
        self.db.save_order(order)
        if self.audit:
            self.audit.append("ORDER_CREATED", "order", oid, {"total_cents": total_cents})
        return order

    def get_order(self, order_id: str) -> Order:
        order = self.db.get_order(order_id)
        if order is None:
            raise NotFoundError(f"Order not found: {order_id}")
        return order

    def transition_status(
        self,
        order_id: str,
        new_status: OrderStatus,
        expected_version: Optional[int] = None,
    ) -> Order:
        order = self.get_order(order_id)
        if isinstance(new_status, str):
            new_status = OrderStatus(new_status)
        order.status = new_status
        order.version += 1
        order.history.append(new_status.value)
        self.db.save_order(order)
        if self.audit:
            self.audit.append(
                "ORDER_STATUS_CHANGED",
                "order",
                order_id,
                {"status": new_status.value, "version": order.version},
            )
        return order
