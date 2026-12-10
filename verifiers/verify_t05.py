"""Hidden acceptance verifier for Task 5 (Bugfix Repo).

Usage:
    python verifiers/verify_t05.py <path_to_agent_T05_workspace>
"""

import subprocess
import sys
import threading
import unittest
from pathlib import Path


def run_verifier(repo_path: Path) -> int:
    src_dir = repo_path / "src"
    if not src_dir.is_dir():
        print(f"[ERROR] src directory not found in {repo_path}")
        return 2

    # 1. Run the repository's own test suite first
    print("== Step 1: Running repo's own unit tests ==")
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=str(repo_path),
        capture_output=True,
        text=True,
    )
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
        print("[FAIL] Existing repo tests failed!")
        return 1

    # 2. Import agent's shopcore and run hidden regression checks
    sys.path.insert(0, str(src_dir))
    from shopcore.exceptions import ConcurrencyConflictError, InvalidStateTransitionError
    from shopcore.models import Order, OrderItem, OrderStatus
    from shopcore.services import OrderService, ProductService, ReportService
    from shopcore.storage import CacheLayer, MemoryDB
    from shopcore.utils import to_business_date

    class HiddenT05RegressionTests(unittest.TestCase):
        # --- Bug 1: Timezone conversion & date-range boundary ---
        def test_bug1_utc_plus_8_cross_day_conversion(self) -> None:
            # 2026-06-01 18:30 UTC == 2026-06-02 02:30 UTC+8
            self.assertEqual(to_business_date("2026-06-01T18:30:00Z", tz_offset_hours=8), "2026-06-02")
            # 2026-06-02 02:00 UTC == 2026-06-01 21:00 UTC-5
            self.assertEqual(to_business_date("2026-06-02T02:00:00Z", tz_offset_hours=-5), "2026-06-01")

        def test_bug1_daily_revenue_filter_uses_business_date(self) -> None:
            db = MemoryDB()
            db.save_order(
                Order("o_late_utc", "u1", [OrderItem("p1", 1, 5000)], 5000, "2026-06-01T18:30:00Z", OrderStatus.PAID)
            )
            db.save_order(
                Order("o_day2_utc", "u1", [OrderItem("p1", 1, 3000)], 3000, "2026-06-02T04:00:00Z", OrderStatus.SHIPPED)
            )
            db.save_order(
                Order("o_next_biz_day", "u1", [OrderItem("p1", 1, 7000)], 7000, "2026-06-02T17:00:00Z", OrderStatus.PAID)
            )
            reports = ReportService(db)
            rev = reports.daily_revenue(start_date="2026-06-02", end_date="2026-06-02", tz_offset_hours=8)
            self.assertEqual(rev, {"2026-06-02": 8000})

        # --- Bug 2: Product price update cache invalidation (item + category) ---
        def test_bug2_price_update_invalidates_item_and_category_cache(self) -> None:
            db = MemoryDB()
            cache = CacheLayer(namespace="prod_ns")
            svc = ProductService(db, cache)
            svc.create_product("p1", "SKU-1", "SSD 1TB", "storage", 49900, 20)

            # Warm BOTH caches
            self.assertEqual(svc.get_product("p1").price_cents, 49900)
            self.assertEqual(svc.list_by_category("storage")[0].price_cents, 49900)

            # Update price
            svc.update_price("p1", 39900)

            # Both item lookup and category list must reflect new price immediately
            self.assertEqual(svc.get_product("p1").price_cents, 39900)
            cat_items = svc.list_by_category("storage")
            self.assertEqual(len(cat_items), 1)
            self.assertEqual(cat_items[0].price_cents, 39900)

        def test_bug2_cache_delete_prefix_respects_namespace(self) -> None:
            cache = CacheLayer(namespace="custom_ns")
            cache.set("category:books", [1, 2])
            cache.set("category:toys", [3])
            cache.set("product:p1", {"id": "p1"})
            removed = cache.delete_prefix("category:")
            self.assertEqual(removed, 2)
            self.assertIsNone(cache.get("category:books"))
            self.assertIsNone(cache.get("category:toys"))
            self.assertIsNotNone(cache.get("product:p1"))

        # --- Bug 3: State machine guard & optimistic concurrency ---
        def test_bug3_rejects_backward_or_terminal_status_overwrite(self) -> None:
            db = MemoryDB()
            products = ProductService(db)
            orders = OrderService(db)
            products.create_product("p1", "SKU-1", "Chair", "office", 50000, 10)
            o = orders.create_order("u1", [("p1", 1)], "2026-06-01T10:00:00Z")

            orders.transition_status(o.order_id, OrderStatus.PAID)
            orders.transition_status(o.order_id, OrderStatus.SHIPPED)

            # Delayed PAID callback must NOT revert SHIPPED back to PAID
            with self.assertRaises(InvalidStateTransitionError):
                orders.transition_status(o.order_id, OrderStatus.PAID)
            self.assertEqual(orders.get_order(o.order_id).status, OrderStatus.SHIPPED)

            # Cancelled order cannot be revived to PAID
            o2 = orders.create_order("u1", [("p1", 1)], "2026-06-01T10:05:00Z")
            orders.transition_status(o2.order_id, OrderStatus.CANCELLED)
            with self.assertRaises(InvalidStateTransitionError):
                orders.transition_status(o2.order_id, OrderStatus.PAID)
            self.assertEqual(orders.get_order(o2.order_id).status, OrderStatus.CANCELLED)

        def test_bug3_expected_version_conflict_and_thread_safety(self) -> None:
            db = MemoryDB()
            products = ProductService(db)
            orders = OrderService(db)
            products.create_product("p1", "SKU-1", "Desk", "office", 90000, 10)
            o = orders.create_order("u1", [("p1", 1)], "2026-06-01T10:00:00Z")
            self.assertEqual(o.version, 1)

            # Stale expected_version must raise ConcurrencyConflictError
            orders.transition_status(o.order_id, OrderStatus.PAID, expected_version=1)
            with self.assertRaises(ConcurrencyConflictError):
                orders.transition_status(o.order_id, OrderStatus.SHIPPED, expected_version=1)

            # Concurrent racing transitions from same expected_version -> only one succeeds
            o2 = orders.create_order("u1", [("p1", 1)], "2026-06-01T10:10:00Z")
            barrier = threading.Barrier(6)
            results: list[str] = []
            lock = threading.Lock()

            def worker(target: OrderStatus) -> None:
                barrier.wait()
                try:
                    orders.transition_status(o2.order_id, target, expected_version=1)
                    with lock:
                        results.append("ok")
                except (ConcurrencyConflictError, InvalidStateTransitionError):
                    with lock:
                        results.append("rejected")

            threads = [
                threading.Thread(target=worker, args=(OrderStatus.PAID if i % 2 == 0 else OrderStatus.CANCELLED,))
                for i in range(6)
            ]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

            self.assertEqual(results.count("ok"), 1)
            self.assertEqual(results.count("rejected"), 5)

    print("== Step 2: Running hidden T05 regression tests ==")
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(HiddenT05RegressionTests)
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t05.py <path_to_T05_workspace>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
