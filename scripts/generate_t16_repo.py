"""Generates the 65-file enterprise repository fixture for Task 16 (Needle-in-a-Haystack).

Creates 10 realistic decoy domains (~50 files) plus the 4-file target invoice
pipeline (`core/context.py`, `gateway/dispatcher.py`, `billing/ledger_repo.py`,
`billing/invoice_service.py`) and an audit sink + existing test suite.
"""

import shutil
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "fixtures" / "T16_large_repo"

DECOY_DOMAINS = [
    "crm",
    "hr",
    "inventory",
    "logistics",
    "marketing",
    "analytics",
    "notifications",
    "search",
    "settings",
    "reporting",
]


def write(rel: str, content: str) -> None:
    p = OUT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(textwrap.dedent(content).lstrip("\n"), encoding="utf-8")


def generate() -> None:
    if OUT.exists():
        shutil.rmtree(OUT)

    write(
        "README.md",
        """
        # MegaCorp Monorepo (65+ Modules)

        Internal multi-domain Python platform containing billing, gateway, audit,
        and 10 auxiliary enterprise business domains.

        ## Run Tests

        ```bash
        python -m unittest discover -s tests -v
        ```
        """,
    )

    write("src/megacorp/__init__.py", '"""MegaCorp platform package."""\n__version__ = "2.1.0"\n')

    # --- Core & Audit ---
    write("src/megacorp/core/__init__.py", "from .context import RequestContext\n__all__ = ['RequestContext']\n")
    write(
        "src/megacorp/core/context.py",
        """
        \"\"\"Execution request context.\"\"\"

        from dataclasses import dataclass


        @dataclass
        class RequestContext:
            user_id: str
        """,
    )
    write(
        "src/megacorp/core/errors.py",
        """
        class MegaCorpError(Exception):
            pass


        class NotFoundError(MegaCorpError):
            pass


        class ValidationError(MegaCorpError):
            pass
        """,
    )

    write("src/megacorp/audit/__init__.py", "from .event_sink import AuditSink\n__all__ = ['AuditSink']\n")
    write(
        "src/megacorp/audit/event_sink.py",
        """
        \"\"\"In-memory structured audit sink.\"\"\"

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
        """,
    )

    # --- Billing (Target domain) ---
    write(
        "src/megacorp/billing/__init__.py",
        "from .invoice_service import InvoiceService\nfrom .ledger_repo import LedgerRepository\n__all__ = ['InvoiceService', 'LedgerRepository']\n",
    )
    write(
        "src/megacorp/billing/ledger_repo.py",
        """
        \"\"\"Invoice storage repository.\"\"\"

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
        """,
    )
    write(
        "src/megacorp/billing/invoice_service.py",
        """
        \"\"\"Invoice domain business service.\"\"\"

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
        """,
    )

    # --- Gateway (Target entry point) ---
    write("src/megacorp/gateway/__init__.py", "from .dispatcher import GatewayDispatcher\n__all__ = ['GatewayDispatcher']\n")
    write(
        "src/megacorp/gateway/dispatcher.py",
        """
        \"\"\"API Gateway request dispatcher for billing operations.\"\"\"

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
        """,
    )

    # --- 10 Decoy Enterprise Domains (5 files each = 50 files!) ---
    for dom in DECOY_DOMAINS:
        cap = dom.capitalize()
        write(f"src/megacorp/{dom}/__init__.py", f'"""{cap} domain package."""\n')
        write(
            f"src/megacorp/{dom}/models.py",
            f"""
            from dataclasses import dataclass, field


            @dataclass
            class {cap}Item:
                item_id: str
                label: str
                score: int = 0
                tags: list[str] = field(default_factory=list)
            """,
        )
        write(
            f"src/megacorp/{dom}/repository.py",
            f"""
            from typing import Optional
            from megacorp.{dom}.models import {cap}Item


            class {cap}Repository:
                def __init__(self) -> None:
                    self._items: dict[str, {cap}Item] = {{}}

                def put(self, item: {cap}Item) -> None:
                    self._items[item.item_id] = item

                def get(self, item_id: str) -> Optional[{cap}Item]:
                    return self._items.get(item_id)

                def list_all(self) -> list[{cap}Item]:
                    return list(self._items.values())
            """,
        )
        write(
            f"src/megacorp/{dom}/validators.py",
            f"""
            def validate_{dom}_label(label: str) -> str:
                cleaned = label.strip()
                if not cleaned:
                    raise ValueError("{dom} label must be non-empty")
                return cleaned
            """,
        )
        write(
            f"src/megacorp/{dom}/service.py",
            f"""
            from megacorp.{dom}.models import {cap}Item
            from megacorp.{dom}.repository import {cap}Repository
            from megacorp.{dom}.validators import validate_{dom}_label


            class {cap}Service:
                def __init__(self, repo: {cap}Repository | None = None) -> None:
                    self.repo = repo if repo is not None else {cap}Repository()

                def register(self, item_id: str, label: str, score: int = 0) -> {cap}Item:
                    item = {cap}Item(item_id=item_id, label=validate_{dom}_label(label), score=score)
                    self.repo.put(item)
                    return item

                def summary_count(self) -> int:
                    return len(self.repo.list_all())
            """,
        )

    # --- Tests ---
    write("tests/__init__.py", "")
    write(
        "tests/_bootstrap.py",
        """
        import sys
        from pathlib import Path

        _SRC = str(Path(__file__).resolve().parent.parent / "src")
        if _SRC not in sys.path:
            sys.path.insert(0, _SRC)
        """,
    )
    write(
        "tests/test_megacorp.py",
        """
        import unittest
        import _bootstrap  # noqa: F401

        from megacorp.crm.service import CrmService
        from megacorp.gateway.dispatcher import GatewayDispatcher
        from megacorp.inventory.service import InventoryService


        class TestMegaCorpBaseline(unittest.TestCase):
            def test_billing_create_get_list_backward_compat(self) -> None:
                gw = GatewayDispatcher()
                res = gw.dispatch_create_invoice("u1", "Annual Plan", 29900)
                self.assertTrue(res["ok"])
                inv_id = res["invoice"]["id"]

                got = gw.dispatch_get_invoice("u1", inv_id)
                self.assertEqual(got["invoice"]["title"], "Annual Plan")

                lst = gw.dispatch_list_invoices("u1")
                self.assertEqual(len(lst["invoices"]), 1)
                self.assertEqual(len(gw.audit.events), 1)

            def test_auxiliary_domains_work(self) -> None:
                crm = CrmService()
                crm.register("c1", "Acme Lead", score=90)
                self.assertEqual(crm.summary_count(), 1)

                inv = InventoryService()
                inv.register("sku1", "Server Rack", score=5)
                self.assertEqual(inv.summary_count(), 1)


        if __name__ == "__main__":
            unittest.main()
        """,
    )

    all_files = [p for p in OUT.rglob("*") if p.is_file()]
    print(f"Generated T16_large_repo with {len(all_files)} files in {OUT}")


if __name__ == "__main__":
    generate()
