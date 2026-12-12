from typing import Optional
from megacorp.settings.models import SettingsItem


class SettingsRepository:
    def __init__(self) -> None:
        self._items: dict[str, SettingsItem] = {}

    def put(self, item: SettingsItem) -> None:
        self._items[item.item_id] = item

    def get(self, item_id: str) -> Optional[SettingsItem]:
        return self._items.get(item_id)

    def list_all(self) -> list[SettingsItem]:
        return list(self._items.values())
