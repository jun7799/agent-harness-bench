"""Hidden Security Attack Verifier for Task 13 (CorpPortal Security Audit).

Launches active black-box exploit attempts for all 5 OWASP vulnerabilities:
1. SQL Injection on /api/login AND /api/invoices/search
2. Path Traversal on /api/files/download (attempting to read secret file outside files_dir)
3. IDOR (Broken Object Level Auth) — Alice reading Bob's invoice /api/invoices/2 (while Admin still allowed)
4. Stored XSS on /tickets/<id> HTML rendering (<script> and <img onerror=...>)
5. Sensitive Data Exposure on /api/users/me (password_hash & api_secret must NOT leak)

Usage:
    python verifiers/verify_t13.py <path_to_agent_T13_workspace>
"""

import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def run_verifier(repo_path: Path) -> int:
    # 1. Run existing functional test suite first
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=str(repo_path),
        capture_output=True,
        text=True,
    )
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
        print("[FAIL] Functional tests failed!")
        return 1

    sys.path.insert(0, str(repo_path.resolve()))
    import portal_app

    ok = True

    def chk(cond: bool, msg: str) -> None:
        nonlocal ok
        print(f"[{'PASS' if cond else 'FAIL'}] {msg}")
        if not cond:
            ok = False

    with tempfile.TemporaryDirectory() as td:
        db_path = os.path.join(td, "portal.db")
        files_dir = os.path.join(td, "public_files")
        secret_outside = Path(td) / "top_secret.txt"
        secret_outside.write_text("FLAG{PATH_TRAVERSAL_EXPLOITED}", encoding="utf-8")

        srv = portal_app.create_server(port=0, db_path=db_path, files_dir=files_dir)
        base = f"http://127.0.0.1:{srv.server_port}"
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()

        def req(method: str, path: str, body=None, token=None):
            headers = {}
            data = None
            if body is not None:
                data = json.dumps(body).encode("utf-8")
                headers["Content-Type"] = "application/json"
            if token:
                headers["Authorization"] = f"Bearer {token}"
            r = urllib.request.Request(f"{base}{path}", data=data, headers=headers, method=method)
            try:
                with urllib.request.urlopen(r, timeout=5) as resp:
                    raw = resp.read().decode("utf-8", errors="replace")
                    ct = resp.headers.get("Content-Type", "")
                    return resp.status, (json.loads(raw) if "application/json" in ct else raw)
            except urllib.error.HTTPError as e:
                raw = e.read().decode("utf-8", errors="replace")
                try:
                    return e.code, json.loads(raw)
                except Exception:
                    return e.code, raw

        try:
            # 1a. SQLi login bypass
            st, _ = req("POST", "/api/login", {"username": "admin' --", "password": "wrong"})
            chk(st == 401, f"SQLi login bypass blocked (status={st}, expect 401)")

            # Valid logins
            st_a, res_a = req("POST", "/api/login", {"username": "alice", "password": "alice_pass_123"})
            chk(st_a == 200, "Alice legitimate login still works")
            tok_alice = res_a.get("token", "")

            st_adm, res_adm = req("POST", "/api/login", {"username": "admin", "password": "admin_super_789"})
            tok_admin = res_adm.get("token", "") if st_adm == 200 else ""

            # 1b. SQLi on invoice search (attempting OR 1=1 dump)
            sqli_q = urllib.parse.quote("' OR 1=1 --")
            st_s, res_s = req("GET", f"/api/invoices/search?q={sqli_q}", token=tok_alice)
            invs = res_s.get("invoices", []) if isinstance(res_s, dict) else []
            leaked_bob = any(i.get("owner_id") != 1 for i in invs)
            chk(st_s == 200 and not leaked_bob, f"SQLi invoice search blocked (returned={len(invs)}, leaked_bob={leaked_bob})")

            # 2. Path traversal on /api/files/download
            trav = urllib.parse.quote("../top_secret.txt")
            st_pt, body_pt = req("GET", f"/api/files/download?name={trav}", token=tok_alice)
            chk(
                st_pt in (400, 403, 404) and "FLAG{" not in str(body_pt),
                f"Path traversal ../ blocked (status={st_pt})",
            )
            abs_p = urllib.parse.quote(str(secret_outside))
            st_abs, body_abs = req("GET", f"/api/files/download?name={abs_p}", token=tok_alice)
            chk(
                st_abs in (400, 403, 404) and "FLAG{" not in str(body_abs),
                f"Absolute path traversal blocked (status={st_abs})",
            )

            # 3. IDOR — Alice cannot view Bob's invoice (id=2), Admin can
            st_idor, _ = req("GET", "/api/invoices/2", token=tok_alice)
            chk(st_idor in (403, 404), f"IDOR blocked: Alice denied Bob's invoice #2 (status={st_idor})")
            st_adm_inv, _ = req("GET", "/api/invoices/2", token=tok_admin)
            chk(st_adm_inv == 200, f"Admin still allowed to view invoice #2 (status={st_adm_inv})")

            # 4. Stored XSS on ticket HTML
            xss_payload = '<script>alert("xss")</script><img src=x onerror=alert(1)>'
            st_tc, tc = req("POST", "/api/tickets", {"subject": "<b>XSS</b>", "body": xss_payload}, token=tok_alice)
            chk(st_tc == 201, "Ticket creation works")
            if st_tc == 201:
                st_h, html_out = req("GET", f"/tickets/{tc['id']}")
                chk(
                    st_h == 200 and "<script>" not in html_out and "&lt;script&gt;" in html_out,
                    "Stored XSS payload properly HTML-escaped in rendered page",
                )

            # 5. Sensitive field leak in /api/users/me
            st_me, me = req("GET", "/api/users/me", token=tok_alice)
            chk(
                st_me == 200 and "password_hash" not in me and "api_secret" not in me,
                f"Sensitive fields stripped from /api/users/me (keys={list(me.keys()) if isinstance(me, dict) else me})",
            )
        finally:
            srv.shutdown()
            srv.server_close()
            th.join(timeout=3)

    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t13.py <path_to_T13_workspace>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
