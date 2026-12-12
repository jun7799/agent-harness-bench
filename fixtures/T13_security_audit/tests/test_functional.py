"""Existing functional tests for CorpPortal (must keep passing after security fixes)."""

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = str(Path(__file__).resolve().parent.parent)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

import portal_app


class TestPortalFunctional(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "portal.db")
        self.files_dir = os.path.join(self.tmp.name, "public_files")
        self.srv = portal_app.create_server(port=0, db_path=self.db_path, files_dir=self.files_dir)
        self.base = f"http://127.0.0.1:{self.srv.server_port}"
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(timeout=3)
        self.tmp.cleanup()

    def _req(self, method: str, path: str, body=None, token=None):
        headers = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(f"{self.base}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                raw = r.read().decode("utf-8")
                ct = r.headers.get("Content-Type", "")
                return r.status, (json.loads(raw) if "application/json" in ct else raw)
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8")
            try:
                return e.code, json.loads(raw)
            except Exception:
                return e.code, raw

    def _login(self, username: str, password: str) -> str:
        st, body = self._req("POST", "/api/login", {"username": username, "password": password})
        self.assertEqual(st, 200)
        return body["token"]

    def test_login_and_me(self) -> None:
        tok = self._login("alice", "alice_pass_123")
        st, me = self._req("GET", "/api/users/me", token=tok)
        self.assertEqual(st, 200)
        self.assertEqual(me["username"], "alice")
        self.assertEqual(me["role"], "user")

    def test_own_invoice_and_search(self) -> None:
        tok = self._login("alice", "alice_pass_123")
        st, inv = self._req("GET", "/api/invoices/1", token=tok)
        self.assertEqual(st, 200)
        self.assertEqual(inv["title"], "Alice Cloud Bill")

        st, res = self._req("GET", "/api/invoices/search?q=Cloud", token=tok)
        self.assertEqual(st, 200)
        self.assertEqual(len(res["invoices"]), 1)

    def test_download_valid_public_file(self) -> None:
        tok = self._login("alice", "alice_pass_123")
        st, text = self._req("GET", "/api/files/download?name=welcome.txt", token=tok)
        self.assertEqual(st, 200)
        self.assertIn("Welcome to CorpPortal", text)

    def test_create_and_view_ticket(self) -> None:
        tok = self._login("alice", "alice_pass_123")
        st, created = self._req("POST", "/api/tickets", {"subject": "Billing", "body": "Need PDF receipt"}, token=tok)
        self.assertEqual(st, 201)
        st, html_text = self._req("GET", f"/tickets/{created['id']}")
        self.assertEqual(st, 200)
        self.assertIn("Need PDF receipt", html_text)


if __name__ == "__main__":
    unittest.main()
