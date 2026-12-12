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
