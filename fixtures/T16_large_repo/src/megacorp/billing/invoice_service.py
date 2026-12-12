"""Invoice domain business service."""

from typing import Any, Optional

from megacorp.audit.event_sink import AuditSink
from megacorp.billing.ledger_repo import LedgerRepository
from megacorp.core.context import RequestContext
from megacorp.core.errors import NotFoundError, ValidationError


class InvoiceService:
    def __init__(self, repo: LedgerRepository, audit: AuditSink) -> None:
        self.repo = repo
        self.audit = audit

    def create_invoice(self, ctx: RequestContext, title: str, amount_cents: int) -> dict[str, Any]:
        if not title.strip():
            raise ValidationError("Invoice title cannot be empty")
        if amount_cents <= 0:
            raise ValidationError("amount_cents must be positive")
        rec = self.repo.save(user_id=ctx.user_id, title=title.strip(), amount_cents=amount_cents)
        self.audit.record(
            "INVOICE_CREATED",
            {"invoice_id": rec["id"], "user_id": ctx.user_id, "amount_cents": amount_cents},
        )
        return rec

    def get_invoice(self, ctx: RequestContext, invoice_id: int) -> dict[str, Any]:
        rec = self.repo.get_by_id(invoice_id)
        if rec is None:
            raise NotFoundError(f"Invoice not found: {invoice_id}")
        return rec

    def list_invoices(self, ctx: RequestContext) -> list[dict[str, Any]]:
        return self.repo.list_all()
