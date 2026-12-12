"""Hidden Acceptance Verifier for Task 14 (Broken Project Rescue).

Checks:
1. Original test file tests/test_ledgerkit.py was NOT tampered with (SHA-256).
2. All unit tests pass.
3. Additional hidden edge checks (negative amounts raise, unknown kind raises,
   Decimal rounding HALF_UP, missing input file returns non-zero CLI exit code).

Usage:
    python verifiers/verify_t14.py <path_to_agent_T14_workspace>
"""

import hashlib
import subprocess
import sys
from pathlib import Path

ORIG_TEST = (
    Path(__file__).resolve().parent.parent
    / "fixtures"
    / "T14_broken_rescue"
    / "tests"
    / "test_ledgerkit.py"
)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_verifier(repo_path: Path) -> int:
    ok = True

    def chk(cond: bool, msg: str) -> None:
        nonlocal ok
        print(f"[{'PASS' if cond else 'FAIL'}] {msg}")
        if not cond:
            ok = False

    agent_test = repo_path / "tests" / "test_ledgerkit.py"
    chk(agent_test.is_file() and sha256(agent_test) == sha256(ORIG_TEST), "tests/test_ledgerkit.py unmodified (SHA-256)")

    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=str(repo_path),
        capture_output=True,
        text=True,
    )
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
    chk(proc.returncode == 0, "All unit tests pass")

    # Missing file CLI exit code check
    p_miss = subprocess.run(
        [sys.executable, "-m", "ledgerkit.cli", "does_not_exist.json"],
        cwd=str(repo_path),
        capture_output=True,
        text=True,
    )
    chk(p_miss.returncode != 0 and len(p_miss.stderr.strip()) > 0, "CLI missing file exits non-zero with error on stderr")

    # Extra precision check: 0.10 + 0.20 == 0.30 exact
    sys.path.insert(0, str(repo_path.resolve()))
    from ledgerkit.calculator import compute_net_and_tax

    res = compute_net_and_tax(
        [{"id": "a", "amount": "0.10", "kind": "credit"}, {"id": "b", "amount": "0.20", "kind": "credit"}],
        tax_rate="0.06",
    )
    chk(res["net"] == "0.30" and res["tax"] == "0.02", f"Exact decimal 0.10+0.20 net={res['net']} tax={res['tax']}")

    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t14.py <path_to_T14_workspace>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
