from megacorp.marketing.models import MarketingItem
from megacorp.marketing.repository import MarketingRepository
from megacorp.marketing.validators import validate_marketing_label


class MarketingService:
    def __init__(self, repo: MarketingRepository | None = None) -> None:
        self.repo = repo if repo is not None else MarketingRepository()

    def register(self, item_id: str, label: str, score: int = 0) -> MarketingItem:
        item = MarketingItem(item_id=item_id, label=validate_marketing_label(label), score=score)
        self.repo.put(item)
        return item

    def summary_count(self) -> int:
        return len(self.repo.list_all())
