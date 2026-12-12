from megacorp.search.models import SearchItem
from megacorp.search.repository import SearchRepository
from megacorp.search.validators import validate_search_label


class SearchService:
    def __init__(self, repo: SearchRepository | None = None) -> None:
        self.repo = repo if repo is not None else SearchRepository()

    def register(self, item_id: str, label: str, score: int = 0) -> SearchItem:
        item = SearchItem(item_id=item_id, label=validate_search_label(label), score=score)
        self.repo.put(item)
        return item

    def summary_count(self) -> int:
        return len(self.repo.list_all())
