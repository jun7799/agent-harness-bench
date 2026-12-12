"""In-memory structured audit sink."""

from typing import Any


class AuditSink:
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def record(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        entry = {"action": action, **payload}
        self.events.append(entry)
        return entry

    def query(self, action: str | None = None) -> list[dict[str, Any]]:
        if action is None:
            return list(self.events)
        return [e for e in self.events if e.get("action") == action]
