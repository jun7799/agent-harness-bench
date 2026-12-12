from typing import Optional
from megacorp.notifications.models import NotificationsItem


class NotificationsRepository:
    def __init__(self) -> None:
        self._items: dict[str, NotificationsItem] = {}

    def put(self, item: NotificationsItem) -> None:
        self._items[item.item_id] = item

    def get(self, item_id: str) -> Optional[NotificationsItem]:
        return self._items.get(item_id)

    def list_all(self) -> list[NotificationsItem]:
        return list(self._items.values())
