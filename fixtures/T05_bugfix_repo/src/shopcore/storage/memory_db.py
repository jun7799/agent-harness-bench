"""In-memory relational-style repository store."""

from typing import Optional

from shopcore.models import Coupon, Order, Product, User


class MemoryDB:
    def __init__(self) -> None:
        self.users: dict[str, User] = {}
        self.products: dict[str, Product] = {}
        self.orders: dict[str, Order] = {}
        self.coupons: dict[str, Coupon] = {}

    def save_user(self, user: User) -> None:
        self.users[user.user_id] = user

    def get_user(self, user_id: str) -> Optional[User]:
        return self.users.get(user_id)

    def save_product(self, product: Product) -> None:
        self.products[product.product_id] = product.clone()

    def get_product(self, product_id: str) -> Optional[Product]:
        p = self.products.get(product_id)
        return p.clone() if p is not None else None

    def list_products(self, category: Optional[str] = None) -> list[Product]:
        items = self.products.values()
        if category is not None:
            items = [p for p in items if p.category == category]
        return [p.clone() for p in items]

    def save_order(self, order: Order) -> None:
        self.orders[order.order_id] = order

    def get_order(self, order_id: str) -> Optional[Order]:
        return self.orders.get(order_id)

    def list_orders(self) -> list[Order]:
        return list(self.orders.values())

    def save_coupon(self, coupon: Coupon) -> None:
        self.coupons[coupon.code] = coupon

    def get_coupon(self, code: str) -> Optional[Coupon]:
        return self.coupons.get(code)
