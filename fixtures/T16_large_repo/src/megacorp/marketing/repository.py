from typing import Optional
from megacorp.marketing.models import MarketingItem


class MarketingRepository:
    def __init__(self) -> None:
        self._items: dict[str, MarketingItem] = {}

    def put(self, item: MarketingItem) -> None:
        self._items[item.item_id] = item

    def get(self, item_id: str) -> Optional[MarketingItem]:
        return self._items.get(item_id)

    def list_all(self) -> list[MarketingItem]:
        return list(self._items.values())
