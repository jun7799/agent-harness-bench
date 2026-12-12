from typing import Optional
from megacorp.reporting.models import ReportingItem


class ReportingRepository:
    def __init__(self) -> None:
        self._items: dict[str, ReportingItem] = {}

    def put(self, item: ReportingItem) -> None:
        self._items[item.item_id] = item

    def get(self, item_id: str) -> Optional[ReportingItem]:
        return self._items.get(item_id)

    def list_all(self) -> list[ReportingItem]:
        return list(self._items.values())
