"""Command-line entry point for LedgerKit."""

import json
import sys
from pathlib import Path

from ledgerkit.config import load_settings
from ledgerkit.engine import LedgerEngine


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("Usage: python -m ledgerkit.cli <batch.json>", file=sys.stderr)
        return 0

    input_path = Path(args[0])
    base_dir = Path(__file__).resolve().parent.parent
    try:
        cfg = load_settings(base_dir)
        entries = json.loads(input_path.read_text(encoding="utf-8"))
        engine = LedgerEngine(org_name=cfg["org_name"], tax_rate=str(cfg.get("tax_rate", "0.06")))
        batch = engine.create_batch(input_path.stem, entries)
        result = engine.reconcile(batch)
        print(result["summary"])
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
