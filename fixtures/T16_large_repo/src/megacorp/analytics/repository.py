from typing import Optional
from megacorp.analytics.models import AnalyticsItem


class AnalyticsRepository:
    def __init__(self) -> None:
        self._items: dict[str, AnalyticsItem] = {}

    def put(self, item: AnalyticsItem) -> None:
        self._items[item.item_id] = item

    def get(self, item_id: str) -> Optional[AnalyticsItem]:
        return self._items.get(item_id)

    def list_all(self) -> list[AnalyticsItem]:
        return list(self._items.values())
