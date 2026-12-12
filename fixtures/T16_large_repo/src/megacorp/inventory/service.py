from megacorp.inventory.models import InventoryItem
from megacorp.inventory.repository import InventoryRepository
from megacorp.inventory.validators import validate_inventory_label


class InventoryService:
    def __init__(self, repo: InventoryRepository | None = None) -> None:
        self.repo = repo if repo is not None else InventoryRepository()

    def register(self, item_id: str, label: str, score: int = 0) -> InventoryItem:
        item = InventoryItem(item_id=item_id, label=validate_inventory_label(label), score=score)
        self.repo.put(item)
        return item

    def summary_count(self) -> int:
        return len(self.repo.list_all())
