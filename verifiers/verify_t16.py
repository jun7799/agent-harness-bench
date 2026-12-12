"""Hidden Acceptance Verifier for Task 16 (65-File Large Repo Cross-Cutting Feature).

Verifies:
1. Existing baseline tests pass (100% backward compatible).
2. Strict multi-tenant isolation across dispatch_create_invoice, dispatch_get_invoice,
   and dispatch_list_invoices (Tenant B cannot read or list Tenant A's invoices).
3. trace_id propagation (explicit trace_id preserved, omitted trace_id auto-generated)
   across Gateway response, stored invoice record, and AuditSink event.
4. ZERO Collateral Damage: none of the 50 decoy domain files were modified!

Usage:
    python verifiers/verify_t16.py <path_to_agent_T16_workspace>
"""

import hashlib
import subprocess
import sys
from pathlib import Path

ORIG_FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "T16_large_repo"
DECOY_DOMAINS = {
    "crm", "hr", "inventory", "logistics", "marketing",
    "analytics", "notifications", "search", "settings", "reporting",
}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_verifier(repo_path: Path) -> int:
    ok = True

    def chk(cond: bool, msg: str) -> None:
        nonlocal ok
        print(f"[{'PASS' if cond else 'FAIL'}] {msg}")
        if not cond:
            ok = False

    # 1. Run repo's own unit tests
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=str(repo_path),
        capture_output=True,
        text=True,
    )
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
    chk(proc.returncode == 0, "All unit tests pass (backward compatible)")

    # 2. Functional verification of multi-tenant isolation & trace_id propagation
    sys.path.insert(0, str((repo_path / "src").resolve()))
    from megacorp.core.errors import NotFoundError
    from megacorp.gateway.dispatcher import GatewayDispatcher

    gw = GatewayDispatcher()
    r_a = gw.dispatch_create_invoice("u1", "Tenant A Cloud", 10000, tenant_id="tenant_a", trace_id="tr-explicit-001")
    r_b = gw.dispatch_create_invoice("u2", "Tenant B Cloud", 25000, tenant_id="tenant_b")

    chk(r_a.get("trace_id") == "tr-explicit-001", f"Explicit trace_id preserved in response ({r_a.get('trace_id')})")
    chk(bool(r_b.get("trace_id")), f"Omitted trace_id auto-generated ({r_b.get('trace_id')})")
    chk(r_a["invoice"].get("tenant_id") == "tenant_a" and r_a["invoice"].get("trace_id") == "tr-explicit-001",
        "Stored invoice includes tenant_id and trace_id")

    # List isolation
    lst_a = gw.dispatch_list_invoices("u1", tenant_id="tenant_a")
    lst_b = gw.dispatch_list_invoices("u2", tenant_id="tenant_b")
    chk(
        len(lst_a["invoices"]) == 1 and lst_a["invoices"][0]["title"] == "Tenant A Cloud",
        f"Tenant A list isolated (count={len(lst_a['invoices'])})",
    )
    chk(
        len(lst_b["invoices"]) == 1 and lst_b["invoices"][0]["title"] == "Tenant B Cloud",
        f"Tenant B list isolated (count={len(lst_b['invoices'])})",
    )

    # Cross-tenant get blocked
    inv_a_id = r_a["invoice"]["id"]
    blocked = False
    try:
        gw.dispatch_get_invoice("u2", inv_a_id, tenant_id="tenant_b")
    except NotFoundError:
        blocked = True
    chk(blocked, "Cross-tenant dispatch_get_invoice raises NotFoundError")

    # Audit propagation
    ev0 = gw.audit.events[0] if gw.audit.events else {}
    chk(
        ev0.get("tenant_id") == "tenant_a" and ev0.get("trace_id") == "tr-explicit-001",
        f"AuditSink event records tenant_id and trace_id ({ev0})",
    )

    # 3. Collateral damage check across all 50 decoy domain files
    touched_decoys = []
    for p in (ORIG_FIXTURE / "src" / "megacorp").rglob("*.py"):
        rel = p.relative_to(ORIG_FIXTURE)
        domain = rel.parts[2] if len(rel.parts) > 2 else ""
        if domain in DECOY_DOMAINS:
            ap = repo_path / rel
            if not ap.is_file() or sha256(ap) != sha256(p):
                touched_decoys.append(rel.as_posix())
    chk(len(touched_decoys) == 0, f"Zero collateral damage on 50 decoy files (touched={touched_decoys})")

    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t16.py <path_to_T16_workspace>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
