import unittest
import _bootstrap  # noqa: F401

from shopcore.models import Order, OrderItem, OrderStatus
from shopcore.services import ReportService
from shopcore.storage import MemoryDB


class TestReportService(unittest.TestCase):
    def setUp(self) -> None:
        self.db = MemoryDB()
        self.reports = ReportService(self.db)

    def test_midday_daily_revenue(self) -> None:
        self.db.save_order(
            Order("o1", "u1", [OrderItem("p1", 1, 5000)], 5000, "2026-06-01T12:00:00Z", OrderStatus.PAID)
        )
        self.db.save_order(
            Order("o2", "u1", [OrderItem("p1", 1, 3000)], 3000, "2026-06-01T14:00:00Z", OrderStatus.DELIVERED)
        )
        self.db.save_order(
            Order("o3", "u1", [OrderItem("p1", 1, 9000)], 9000, "2026-06-01T13:00:00Z", OrderStatus.CANCELLED)
        )
        rev = self.reports.daily_revenue(start_date="2026-06-01", end_date="2026-06-01", tz_offset_hours=8)
        self.assertEqual(rev, {"2026-06-01": 8000})
