"""Text report formatter for reconciled batches."""

from ledgerkit.engine import BatchRecord, LedgerEngine


def format_summary(engine: LedgerEngine, batch: BatchRecord, totals: dict) -> str:
    return (
        f"[{engine.org_name}] Batch={batch.batch_name} "
        f"count={len(batch.entries)} credit={totals['credit']} "
        f"debit={totals['debit']} net={totals['net']} tax={totals['tax']}"
    )
