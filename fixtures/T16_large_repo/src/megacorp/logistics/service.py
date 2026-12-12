from megacorp.logistics.models import LogisticsItem
from megacorp.logistics.repository import LogisticsRepository
from megacorp.logistics.validators import validate_logistics_label


class LogisticsService:
    def __init__(self, repo: LogisticsRepository | None = None) -> None:
        self.repo = repo if repo is not None else LogisticsRepository()

    def register(self, item_id: str, label: str, score: int = 0) -> LogisticsItem:
        item = LogisticsItem(item_id=item_id, label=validate_logistics_label(label), score=score)
        self.repo.put(item)
        return item

    def summary_count(self) -> int:
        return len(self.repo.list_all())
