import unittest
import _bootstrap  # noqa: F401

from shopcore.exceptions import InsufficientStockError
from shopcore.models import OrderStatus
from shopcore.services import OrderService, ProductService
from shopcore.storage import MemoryDB


class TestOrderService(unittest.TestCase):
    def setUp(self) -> None:
        self.db = MemoryDB()
        self.products = ProductService(self.db)
        self.orders = OrderService(self.db)
        self.products.create_product("p1", "SKU-1", "Laptop Stand", "desk", 8900, 5)

    def test_create_and_progress_order(self) -> None:
        order = self.orders.create_order("u1", [("p1", 2)], "2026-06-01T10:00:00Z")
        self.assertEqual(order.total_cents, 17800)
        self.assertEqual(self.db.get_product("p1").stock, 3)

        order = self.orders.transition_status(order.order_id, OrderStatus.PAID)
        self.assertEqual(order.status, OrderStatus.PAID)
        order = self.orders.transition_status(order.order_id, OrderStatus.SHIPPED)
        self.assertEqual(order.status, OrderStatus.SHIPPED)

    def test_insufficient_stock_raises(self) -> None:
        with self.assertRaises(InsufficientStockError):
            self.orders.create_order("u1", [("p1", 10)], "2026-06-01T10:00:00Z")
