from megacorp.analytics.models import AnalyticsItem
from megacorp.analytics.repository import AnalyticsRepository
from megacorp.analytics.validators import validate_analytics_label


class AnalyticsService:
    def __init__(self, repo: AnalyticsRepository | None = None) -> None:
        self.repo = repo if repo is not None else AnalyticsRepository()

    def register(self, item_id: str, label: str, score: int = 0) -> AnalyticsItem:
        item = AnalyticsItem(item_id=item_id, label=validate_analytics_label(label), score=score)
        self.repo.put(item)
        return item

    def summary_count(self) -> int:
        return len(self.repo.list_all())
