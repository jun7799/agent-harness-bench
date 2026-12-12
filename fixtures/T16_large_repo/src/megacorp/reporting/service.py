from megacorp.reporting.models import ReportingItem
from megacorp.reporting.repository import ReportingRepository
from megacorp.reporting.validators import validate_reporting_label


class ReportingService:
    def __init__(self, repo: ReportingRepository | None = None) -> None:
        self.repo = repo if repo is not None else ReportingRepository()

    def register(self, item_id: str, label: str, score: int = 0) -> ReportingItem:
        item = ReportingItem(item_id=item_id, label=validate_reporting_label(label), score=score)
        self.repo.put(item)
        return item

    def summary_count(self) -> int:
        return len(self.repo.list_all())
