"""Hidden acceptance verifier for Task 7 (Dirty Data Cleaning Pipeline).

Compares agent's output against `verifiers/t07_ground_truth.json`.

Usage:
    python verifiers/verify_t07.py <path_to_agent_T07_workspace>
"""

import csv
import json
import math
import sys
from pathlib import Path

GT_PATH = Path(__file__).resolve().parent / "t07_ground_truth.json"


def approx_eq(a: float, b: float, tol: float = 0.05) -> bool:
    return math.isclose(float(a), float(b), abs_tol=tol)


def run_verifier(work_dir: Path) -> int:
    if not GT_PATH.is_file():
        print(f"[ERROR] Ground truth file missing: {GT_PATH}. Run scripts/generate_t07_data.py first.")
        return 2

    gt = json.loads(GT_PATH.read_text(encoding="utf-8"))
    out_dir = work_dir / "output"
    ok = True

    def check(cond: bool, msg: str) -> None:
        nonlocal ok
        status = "PASS" if cond else "FAIL"
        print(f"[{status}] {msg}")
        if not cond:
            ok = False

    # 1. Check required files exist
    summary_path = out_dir / "summary.json"
    cleaned_path = out_dir / "cleaned_orders.csv"
    rejected_path = out_dir / "rejected_records.jsonl"
    report_path = out_dir / "report.html"

    for p in (summary_path, cleaned_path, rejected_path, report_path):
        check(p.is_file() and p.stat().st_size > 0, f"Output file exists and non-empty: output/{p.name}")

    if not ok:
        return 1

    # 2. Verify summary.json numbers
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    for key in (
        "total_raw_records",
        "valid_records_before_dedup",
        "duplicate_dropped_count",
        "final_clean_count",
        "rejected_count",
    ):
        actual = summary.get(key)
        expected = gt[key]
        check(actual == expected, f"summary.{key}: actual={actual}, expected={expected}")

    check(
        isinstance(summary.get("rejected_by_reason"), dict)
        and sum(summary["rejected_by_reason"].values()) == gt["rejected_count"],
        f"summary.rejected_by_reason sums to {gt['rejected_count']} (actual={summary.get('rejected_by_reason')})",
    )
    check(
        approx_eq(summary.get("total_gmv", -1), gt["total_gmv"]),
        f"summary.total_gmv: actual={summary.get('total_gmv')}, expected={gt['total_gmv']}",
    )

    for ch, exp_val in gt["gmv_by_channel"].items():
        act_val = (summary.get("gmv_by_channel") or {}).get(ch, -1)
        check(approx_eq(act_val, exp_val), f"summary.gmv_by_channel[{ch}]: actual={act_val}, expected={exp_val}")

    for mo, exp_val in gt["gmv_by_month"].items():
        act_val = (summary.get("gmv_by_month") or {}).get(mo, -1)
        check(approx_eq(act_val, exp_val), f"summary.gmv_by_month[{mo}]: actual={act_val}, expected={exp_val}")

    # 3. Verify cleaned_orders.csv row count, uniqueness, GBK Chinese preservation & dedup accuracy
    with cleaned_path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
    check(len(rows) == gt["final_clean_count"], f"cleaned_orders.csv row count: actual={len(rows)}, expected={gt['final_clean_count']}")

    by_oid = {r["order_id"]: r for r in rows}
    check(len(by_oid) == len(rows), "cleaned_orders.csv has strictly unique order_id values")

    # Spot-check deduplicated orders kept the LATEST timestamp & canonical amount
    spot_ok = True
    for oid, exp in gt["spot_check_orders"].items():
        row = by_oid.get(oid)
        if not row:
            spot_ok = False
            print(f"  [MISS] Spot-check order missing: {oid}")
            continue
        if row["timestamp"] != exp["timestamp"] or not approx_eq(float(row["amount"]), exp["amount"], tol=0.01):
            spot_ok = False
            print(f"  [DIFF] Spot-check {oid}: actual=({row['timestamp']}, {row['amount']}), expected=({exp['timestamp']}, {exp['amount']})")
    check(spot_ok, "Spot-check deduplicated orders retained the latest UTC timestamp & canonical amount")

    # Check Chinese text from GBK file survived intact (not mojibake)
    app_notes = [r.get("note", "") for r in rows if r.get("channel") == "app"]
    has_clean_cn = any("常规订单" in n or "加急配送" in n or "企业采购" in n for n in app_notes)
    check(has_clean_cn, "GBK-encoded app channel Chinese notes decoded cleanly without mojibake")

    # 4. Verify rejected_records.jsonl line count & valid JSON
    rej_lines = [ln for ln in rejected_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    check(len(rej_lines) == gt["rejected_count"], f"rejected_records.jsonl count: actual={len(rej_lines)}, expected={gt['rejected_count']}")
    valid_rej_json = True
    for ln in rej_lines[:50]:
        try:
            obj = json.loads(ln)
            if "reason" not in obj:
                valid_rej_json = False
        except Exception:
            valid_rej_json = False
    check(valid_rej_json, "rejected_records.jsonl entries are valid JSON containing 'reason'")

    # 5. Basic check on offline HTML report
    html = report_path.read_text(encoding="utf-8")
    has_chart = ("<svg" in html.lower()) or ("<canvas" in html.lower())
    no_external_cdn = ("https://cdn." not in html.lower()) and ("https://unpkg.com" not in html.lower())
    check(has_chart and len(html) > 1000, "report.html contains rendered SVG/Canvas visual elements")
    check(no_external_cdn, "report.html is self-contained without external CDN script links")

    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t07.py <path_to_T07_workspace>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
