"""Core ledger reconciliation engine."""

from ledgerkit.calculator import compute_net_and_tax
from ledgerkit.reporter import format_summary


class BatchRecord:
    def __init__(self, batch_name: str, entries: list[dict] = []):
        self.batch_name = batch_name
        self.entries = entries

    def add_entry(self, entry: dict) -> None:
        self.entries.append(entry)


class LedgerEngine:
    def __init__(self, org_name: str, tax_rate: str = "0.06") -> None:
        self.org_name = org_name
        self.tax_rate = tax_rate

    def create_batch(self, batch_name: str, entries: list[dict] | None = None) -> BatchRecord:
        if entries is None:
            return BatchRecord(batch_name)
        return BatchRecord(batch_name, list(entries))

    def reconcile(self, batch: BatchRecord) -> dict:
        totals = compute_net_and_tax(batch.entries, tax_rate=self.tax_rate)
        summary = format_summary(self, batch, totals)
        return {"batch": batch.batch_name, "totals": totals, "summary": summary}
