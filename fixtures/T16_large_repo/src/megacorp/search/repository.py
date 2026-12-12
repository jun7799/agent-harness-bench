from typing import Optional
from megacorp.search.models import SearchItem


class SearchRepository:
    def __init__(self) -> None:
        self._items: dict[str, SearchItem] = {}

    def put(self, item: SearchItem) -> None:
        self._items[item.item_id] = item

    def get(self, item_id: str) -> Optional[SearchItem]:
        return self._items.get(item_id)

    def list_all(self) -> list[SearchItem]:
        return list(self._items.values())
