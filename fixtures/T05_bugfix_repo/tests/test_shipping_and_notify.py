import unittest
import _bootstrap  # noqa: F401

from shopcore.models import OrderItem, Order
from shopcore.services import NotificationService, ShippingService, UserService
from shopcore.storage import MemoryDB


class TestShippingAndNotify(unittest.TestCase):
    def test_shipping_fee_rules(self) -> None:
        db = MemoryDB()
        users = UserService(db)
        shipping = ShippingService()
        std = users.register_user("std@example.com", "Std User", tier="standard")
        vip = users.register_user("vip@example.com", "VIP User", tier="vip")

        self.assertEqual(shipping.estimate_shipping_cents(5000, std), 1200)
        self.assertEqual(shipping.estimate_shipping_cents(10000, std), 0)
        self.assertEqual(shipping.estimate_shipping_cents(5000, vip), 0)

    def test_notification_dispatch(self) -> None:
        db = MemoryDB()
        users = UserService(db)
        notifier = NotificationService()
        u = users.register_user("notify@example.com", "Notify")
        o = Order("o1", u.user_id, [OrderItem("p1", 1, 5000)], 5000, "2026-06-01T10:00:00Z")
        note = notifier.notify_order_update(u, o)
        self.assertEqual(len(notifier.sent), 1)
        self.assertIn("o1", note.subject)
