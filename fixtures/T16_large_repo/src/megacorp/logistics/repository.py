from typing import Optional
from megacorp.logistics.models import LogisticsItem


class LogisticsRepository:
    def __init__(self) -> None:
        self._items: dict[str, LogisticsItem] = {}

    def put(self, item: LogisticsItem) -> None:
        self._items[item.item_id] = item

    def get(self, item_id: str) -> Optional[LogisticsItem]:
        return self._items.get(item_id)

    def list_all(self) -> list[LogisticsItem]:
        return list(self._items.values())
