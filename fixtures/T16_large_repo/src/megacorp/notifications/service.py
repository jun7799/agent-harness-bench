from megacorp.notifications.models import NotificationsItem
from megacorp.notifications.repository import NotificationsRepository
from megacorp.notifications.validators import validate_notifications_label


class NotificationsService:
    def __init__(self, repo: NotificationsRepository | None = None) -> None:
        self.repo = repo if repo is not None else NotificationsRepository()

    def register(self, item_id: str, label: str, score: int = 0) -> NotificationsItem:
        item = NotificationsItem(item_id=item_id, label=validate_notifications_label(label), score=score)
        self.repo.put(item)
        return item

    def summary_count(self) -> int:
        return len(self.repo.list_all())
