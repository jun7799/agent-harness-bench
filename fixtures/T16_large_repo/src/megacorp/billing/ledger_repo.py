"""Invoice storage repository."""

from typing import Any, Optional


class LedgerRepository:
    def __init__(self) -> None:
        self._next_id = 1
        self._records: list[dict[str, Any]] = []

    def save(self, user_id: str, title: str, amount_cents: int) -> dict[str, Any]:
        rec = {
            "id": self._next_id,
            "user_id": user_id,
            "title": title,
            "amount_cents": amount_cents,
        }
        self._next_id += 1
        self._records.append(rec)
        return dict(rec)

    def get_by_id(self, invoice_id: int) -> Optional[dict[str, Any]]:
        for rec in self._records:
            if rec["id"] == invoice_id:
                return dict(rec)
        return None

    def list_all(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self._records]
