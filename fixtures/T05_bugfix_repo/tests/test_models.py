import unittest
import _bootstrap  # noqa: F401

from shopcore.models import Order, OrderItem, OrderStatus, Product, User


class TestModels(unittest.TestCase):
    def test_user_vip_flag(self) -> None:
        u1 = User(user_id="u1", email="a@example.com", display_name="Alice", tier="standard")
        u2 = User(user_id="u2", email="b@example.com", display_name="Bob", tier="vip")
        self.assertFalse(u1.is_vip())
        self.assertTrue(u2.is_vip())

    def test_product_clone_is_independent(self) -> None:
        p = Product("p1", "SKU1", "Keyboard", "peripherals", 19900, 10)
        copy = p.clone()
        copy.price_cents = 100
        self.assertEqual(p.price_cents, 19900)

    def test_order_item_subtotal(self) -> None:
        item = OrderItem(product_id="p1", quantity=3, unit_price_cents=1500)
        self.assertEqual(item.subtotal_cents, 4500)
        order = Order("o1", "u1", [item], 4500, "2026-06-01T10:00:00Z")
        self.assertEqual(order.status, OrderStatus.PENDING)
