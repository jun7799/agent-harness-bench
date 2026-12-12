from dataclasses import dataclass, field


@dataclass
class CrmItem:
    item_id: str
    label: str
    score: int = 0
    tags: list[str] = field(default_factory=list)
