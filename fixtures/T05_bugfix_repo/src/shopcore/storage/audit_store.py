"""Append-only domain audit trail."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AuditRecord:
    action: str
    entity_type: str
    entity_id: str
    payload: dict[str, Any]


class AuditStore:
    def __init__(self) -> None:
        self._records: list[AuditRecord] = []

    def append(self, action: str, entity_type: str, entity_id: str, payload: dict[str, Any]) -> None:
        self._records.append(
            AuditRecord(
                action=action,
                entity_type=entity_type,
                entity_id=entity_id,
                payload=dict(payload),
            )
        )

    def query(self, entity_type: str | None = None, entity_id: str | None = None) -> list[AuditRecord]:
        result = self._records
        if entity_type is not None:
            result = [r for r in result if r.entity_type == entity_type]
        if entity_id is not None:
            result = [r for r in result if r.entity_id == entity_id]
        return list(result)

    def count(self) -> int:
        return len(self._records)
