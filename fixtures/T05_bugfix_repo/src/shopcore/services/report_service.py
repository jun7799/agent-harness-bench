"""Daily revenue and GMV reporting service."""

from collections import defaultdict
from typing import Optional

from shopcore.config import DEFAULT_CONFIG
from shopcore.models import OrderStatus
from shopcore.storage import MemoryDB
from shopcore.utils import to_business_date


_REVENUE_STATUSES = {
    OrderStatus.PAID,
    OrderStatus.SHIPPED,
    OrderStatus.DELIVERED,
}


class ReportService:
    def __init__(self, db: MemoryDB) -> None:
        self.db = db

    def daily_revenue(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        tz_offset_hours: int = DEFAULT_CONFIG.default_tz_offset_hours,
    ) -> dict[str, int]:
        """Aggregate confirmed order revenue (in cents) grouped by local business date."""
        totals: dict[str, int] = defaultdict(int)
        for order in self.db.list_orders():
            if order.status not in _REVENUE_STATUSES:
                continue
            raw_day = order.created_at[:10]
            if start_date is not None and raw_day < start_date:
                continue
            if end_date is not None and raw_day > end_date:
                continue
            biz_day = to_business_date(order.created_at, tz_offset_hours=tz_offset_hours)
            totals[biz_day] += order.total_cents
        return dict(sorted(totals.items()))

    def status_breakdown(self) -> dict[str, int]:
        counts: dict[str, int] = defaultdict(int)
        for order in self.db.list_orders():
            counts[order.status.value] += 1
        return dict(counts)
