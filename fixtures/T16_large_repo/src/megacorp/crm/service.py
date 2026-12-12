from megacorp.crm.models import CrmItem
from megacorp.crm.repository import CrmRepository
from megacorp.crm.validators import validate_crm_label


class CrmService:
    def __init__(self, repo: CrmRepository | None = None) -> None:
        self.repo = repo if repo is not None else CrmRepository()

    def register(self, item_id: str, label: str, score: int = 0) -> CrmItem:
        item = CrmItem(item_id=item_id, label=validate_crm_label(label), score=score)
        self.repo.put(item)
        return item

    def summary_count(self) -> int:
        return len(self.repo.list_all())
