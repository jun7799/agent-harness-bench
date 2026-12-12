"""Test suite exposing the broken LedgerKit behaviors.

DO NOT weaken or delete these assertions during repair!
"""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ledgerkit.config import load_settings, resolve_data_file
from ledgerkit.engine import LedgerEngine


class TestLedgerKit(unittest.TestCase):
    def test_01_settings_utf8_and_path(self) -> None:
        cfg = load_settings(ROOT)
        self.assertEqual(cfg["org_name"], "星辰财务中心")
        p = resolve_data_file(ROOT, "valid_batch.json")
        self.assertTrue(p.is_file())

    def test_02_batches_do_not_leak_state(self) -> None:
        engine = LedgerEngine("TestOrg", tax_rate="0.06")
        b1 = engine.create_batch("jan")
        b1.add_entry({"id": "1", "amount": "10.00", "kind": "credit"})
        b2 = engine.create_batch("feb")
        b2.add_entry({"id": "2", "amount": "20.00", "kind": "credit"})
        self.assertEqual(len(b1.entries), 1)
        self.assertEqual(len(b2.entries), 1)
        r2 = engine.reconcile(b2)
        self.assertEqual(r2["totals"]["net"], "20.00")

    def test_03_exact_decimal_precision(self) -> None:
        engine = LedgerEngine("TestOrg", tax_rate="0.06")
        entries = [{"id": f"tx-{i}", "amount": "0.10", "kind": "credit"} for i in range(300)]
        entries.append({"id": "tx-extra", "amount": "0.20", "kind": "credit"})
        entries.append({"id": "tx-debit", "amount": "0.20", "kind": "debit"})
        batch = engine.create_batch("precision", entries)
        res = engine.reconcile(batch)
        self.assertEqual(res["totals"]["credit"], "30.20")
        self.assertEqual(res["totals"]["debit"], "0.20")
        self.assertEqual(res["totals"]["net"], "30.00")
        self.assertEqual(res["totals"]["tax"], "1.80")

    def test_04_cli_valid_and_corrupt_exit_codes(self) -> None:
        valid = ROOT / "sample_data" / "valid_batch.json"
        corrupt = ROOT / "sample_data" / "corrupt_batch.json"

        p_ok = subprocess.run(
            [sys.executable, "-m", "ledgerkit.cli", str(valid)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(p_ok.returncode, 0, p_ok.stderr)
        self.assertIn("星辰财务中心", p_ok.stdout)
        self.assertIn("net=15.29", p_ok.stdout)

        p_bad = subprocess.run(
            [sys.executable, "-m", "ledgerkit.cli", str(corrupt)],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(p_bad.returncode, 0)
        self.assertTrue(len(p_bad.stderr.strip()) > 0)

        p_noargs = subprocess.run(
            [sys.executable, "-m", "ledgerkit.cli"],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(p_noargs.returncode, 0)


if __name__ == "__main__":
    unittest.main()
