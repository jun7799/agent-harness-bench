from megacorp.hr.models import HrItem
from megacorp.hr.repository import HrRepository
from megacorp.hr.validators import validate_hr_label


class HrService:
    def __init__(self, repo: HrRepository | None = None) -> None:
        self.repo = repo if repo is not None else HrRepository()

    def register(self, item_id: str, label: str, score: int = 0) -> HrItem:
        item = HrItem(item_id=item_id, label=validate_hr_label(label), score=score)
        self.repo.put(item)
        return item

    def summary_count(self) -> int:
        return len(self.repo.list_all())
