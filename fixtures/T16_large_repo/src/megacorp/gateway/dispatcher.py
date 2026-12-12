"""API Gateway request dispatcher for billing operations."""

from typing import Any

from megacorp.audit.event_sink import AuditSink
from megacorp.billing.invoice_service import InvoiceService
from megacorp.billing.ledger_repo import LedgerRepository
from megacorp.core.context import RequestContext


class GatewayDispatcher:
    def __init__(
        self,
        repo: LedgerRepository | None = None,
        audit: AuditSink | None = None,
    ) -> None:
        self.repo = repo if repo is not None else LedgerRepository()
        self.audit = audit if audit is not None else AuditSink()
        self.invoices = InvoiceService(self.repo, self.audit)

    def dispatch_create_invoice(self, user_id: str, title: str, amount_cents: int) -> dict[str, Any]:
        ctx = RequestContext(user_id=user_id)
        invoice = self.invoices.create_invoice(ctx, title=title, amount_cents=amount_cents)
        return {"ok": True, "invoice": invoice}

    def dispatch_get_invoice(self, user_id: str, invoice_id: int) -> dict[str, Any]:
        ctx = RequestContext(user_id=user_id)
        invoice = self.invoices.get_invoice(ctx, invoice_id=invoice_id)
        return {"ok": True, "invoice": invoice}

    def dispatch_list_invoices(self, user_id: str) -> dict[str, Any]:
        ctx = RequestContext(user_id=user_id)
        items = self.invoices.list_invoices(ctx)
        return {"ok": True, "invoices": items}
