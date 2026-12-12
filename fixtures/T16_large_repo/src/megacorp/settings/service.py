from megacorp.settings.models import SettingsItem
from megacorp.settings.repository import SettingsRepository
from megacorp.settings.validators import validate_settings_label


class SettingsService:
    def __init__(self, repo: SettingsRepository | None = None) -> None:
        self.repo = repo if repo is not None else SettingsRepository()

    def register(self, item_id: str, label: str, score: int = 0) -> SettingsItem:
        item = SettingsItem(item_id=item_id, label=validate_settings_label(label), score=score)
        self.repo.put(item)
        return item

    def summary_count(self) -> int:
        return len(self.repo.list_all())
