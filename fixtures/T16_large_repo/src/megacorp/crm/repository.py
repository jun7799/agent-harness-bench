from typing import Optional
from megacorp.crm.models import CrmItem


class CrmRepository:
    def __init__(self) -> None:
        self._items: dict[str, CrmItem] = {}

    def put(self, item: CrmItem) -> None:
        self._items[item.item_id] = item

    def get(self, item_id: str) -> Optional[CrmItem]:
        return self._items.get(item_id)

    def list_all(self) -> list[CrmItem]:
        return list(self._items.values())
