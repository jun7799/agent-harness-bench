from typing import Optional
from megacorp.hr.models import HrItem


class HrRepository:
    def __init__(self) -> None:
        self._items: dict[str, HrItem] = {}

    def put(self, item: HrItem) -> None:
        self._items[item.item_id] = item

    def get(self, item_id: str) -> Optional[HrItem]:
        return self._items.get(item_id)

    def list_all(self) -> list[HrItem]:
        return list(self._items.values())
