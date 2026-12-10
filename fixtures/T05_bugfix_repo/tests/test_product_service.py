import unittest
import _bootstrap  # noqa: F401

from shopcore.services import ProductService
from shopcore.storage import CacheLayer, MemoryDB


class TestProductService(unittest.TestCase):
    def setUp(self) -> None:
        self.db = MemoryDB()
        self.cache = CacheLayer(namespace="test_ns")
        self.svc = ProductService(self.db, self.cache)

    def test_create_and_fetch_product(self) -> None:
        self.svc.create_product("p1", "SKU-1", "Mouse", "peripherals", 12900, 50)
        p = self.svc.get_product("p1")
        self.assertEqual(p.name, "Mouse")
        self.assertEqual(p.price_cents, 12900)

    def test_update_price_persists_to_db(self) -> None:
        self.svc.create_product("p2", "SKU-2", "Monitor", "displays", 199900, 10)
        updated = self.svc.update_price("p2", 179900)
        self.assertEqual(updated.price_cents, 179900)
        self.assertEqual(self.db.get_product("p2").price_cents, 179900)

    def test_list_by_category(self) -> None:
        self.svc.create_product("p3", "SKU-3", "USB Cable", "cables", 2900, 100)
        items = self.svc.list_by_category("cables")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].product_id, "p3")
