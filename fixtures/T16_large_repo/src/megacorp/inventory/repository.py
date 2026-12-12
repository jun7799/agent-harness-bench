from typing import Optional
from megacorp.inventory.models import InventoryItem


class InventoryRepository:
    def __init__(self) -> None:
        self._items: dict[str, InventoryItem] = {}

    def put(self, item: InventoryItem) -> None:
        self._items[item.item_id] = item

    def get(self, item_id: str) -> Optional[InventoryItem]:
        return self._items.get(item_id)

    def list_all(self) -> list[InventoryItem]:
        return list(self._items.values())
