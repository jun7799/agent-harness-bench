"""Black-box HTTP integration test suite for Legacy TaskTracker API.

DO NOT MODIFY these tests during refactoring: all API contracts must remain identical.
"""

import csv
import io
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

import legacy_app


class TestTaskTrackerIntegration(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test.db")
        self.server = legacy_app.create_server(host="127.0.0.1", port=0, db_path=self.db_path)
        self.port = self.server.server_port
        self.base = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.tmpdir.cleanup()

    def _request(self, method: str, path: str, body=None, token: str | None = None):
        headers = {}
        data = None
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(f"{self.base}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                raw = resp.read().decode("utf-8")
                ctype = resp.headers.get("Content-Type", "")
                parsed = json.loads(raw) if "application/json" in ctype else raw
                return resp.status, parsed, dict(resp.headers)
        except urllib.error.HTTPError as err:
            raw = err.read().decode("utf-8")
            try:
                parsed = json.loads(raw)
            except Exception:
                parsed = raw
            return err.code, parsed, dict(err.headers)

    def _register_and_login(self, email: str, name: str, password: str = "secret123", role: str = "member"):
        status, user, _ = self._request(
            "POST",
            "/api/auth/register",
            {"email": email, "name": name, "password": password, "role": role},
        )
        self.assertEqual(status, 201)
        status, login, _ = self._request("POST", "/api/auth/login", {"email": email, "password": password})
        self.assertEqual(status, 200)
        return user, login["token"]

    def test_01_health_endpoint(self) -> None:
        status, body, _ = self._request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")

    def test_02_auth_register_login_me_and_errors(self) -> None:
        user, token = self._register_and_login("alice@example.com", "Alice")
        # Duplicate email rejected
        status, _, _ = self._request(
            "POST",
            "/api/auth/register",
            {"email": "alice@example.com", "name": "Alice2", "password": "password123"},
        )
        self.assertEqual(status, 409)
        # Wrong password rejected
        status, _, _ = self._request("POST", "/api/auth/login", {"email": "alice@example.com", "password": "wrong"})
        self.assertEqual(status, 401)
        # /me works with token and fails without token
        status, _, _ = self._request("GET", "/api/auth/me")
        self.assertEqual(status, 401)
        status, me, _ = self._request("GET", "/api/auth/me", token=token)
        self.assertEqual(status, 200)
        self.assertEqual(me["id"], user["id"])
        self.assertEqual(me["email"], "alice@example.com")

    def test_03_project_crud_archive_and_permissions(self) -> None:
        _, token_a = self._register_and_login("owner@example.com", "Owner")
        _, token_b = self._register_and_login("other@example.com", "Other")
        _, token_admin = self._register_and_login("admin@example.com", "Admin", role="admin")

        st, proj, _ = self._request(
            "POST",
            "/api/projects",
            {"name": "Platform Q3", "description": "Core roadmap"},
            token=token_a,
        )
        self.assertEqual(st, 201)
        pid = proj["id"]

        # Other non-admin user gets 403
        st, _, _ = self._request("GET", f"/api/projects/{pid}", token=token_b)
        self.assertEqual(st, 403)
        # Admin can view
        st, p_admin, _ = self._request("GET", f"/api/projects/{pid}", token=token_admin)
        self.assertEqual(st, 200)
        self.assertEqual(p_admin["name"], "Platform Q3")

        # Archive project hides it from default list
        st, patched, _ = self._request("PATCH", f"/api/projects/{pid}", {"archived": True}, token=token_a)
        self.assertEqual(st, 200)
        self.assertTrue(patched["archived"])

        st, lst, _ = self._request("GET", "/api/projects", token=token_a)
        self.assertEqual(lst["total"], 0)
        st, lst_all, _ = self._request("GET", "/api/projects?include_archived=1", token=token_a)
        self.assertEqual(lst_all["total"], 1)

        # Cannot create task in archived project
        st, _, _ = self._request("POST", f"/api/projects/{pid}/tasks", {"title": "Blocked"}, token=token_a)
        self.assertEqual(st, 400)

    def test_04_tasks_filtering_sorting_and_updates(self) -> None:
        user, token = self._register_and_login("dev@example.com", "Dev")
        _, proj, _ = self._request("POST", "/api/projects", {"name": "Backend"}, token=token)
        pid = proj["id"]

        t1_st, t1, _ = self._request(
            "POST",
            f"/api/projects/{pid}/tasks",
            {
                "title": "Implement OAuth",
                "description": "JWT and refresh flow",
                "status": "in_progress",
                "priority": "high",
                "tags": ["security", "auth"],
                "due_date": "2020-01-01",
                "assignee_id": user["id"],
            },
            token=token,
        )
        self.assertEqual(t1_st, 201)

        t2_st, t2, _ = self._request(
            "POST",
            f"/api/projects/{pid}/tasks",
            {
                "title": "Fix typo in docs",
                "priority": "low",
                "status": "done",
                "tags": ["docs"],
                "due_date": "2029-12-31",
            },
            token=token,
        )
        self.assertEqual(t2_st, 201)

        t3_st, t3, _ = self._request(
            "POST",
            f"/api/projects/{pid}/tasks",
            {
                "title": "Emergency DB failover",
                "priority": "urgent",
                "status": "todo",
                "tags": ["ops", "security"],
            },
            token=token,
        )
        self.assertEqual(t3_st, 201)

        # Filter by tag + sort by priority
        st, filtered, _ = self._request(
            "GET",
            f"/api/projects/{pid}/tasks?tag=security&sort=priority",
            token=token,
        )
        self.assertEqual(st, 200)
        self.assertEqual([t["id"] for t in filtered["tasks"]], [t3["id"], t1["id"]])

        # Keyword search
        st, searched, _ = self._request("GET", f"/api/projects/{pid}/tasks?q=jwt", token=token)
        self.assertEqual(st, 200)
        self.assertEqual(searched["total"], 1)
        self.assertEqual(searched["tasks"][0]["id"], t1["id"])

        # Patch task
        st, updated, _ = self._request(
            "PATCH",
            f"/api/tasks/{t3['id']}",
            {"status": "done", "tags": ["ops", "resolved"]},
            token=token,
        )
        self.assertEqual(st, 200)
        self.assertEqual(updated["status"], "done")
        self.assertEqual(updated["tags"], ["ops", "resolved"])

        # Invalid status rejected
        st, _, _ = self._request("PATCH", f"/api/tasks/{t3['id']}", {"status": "unknown"}, token=token)
        self.assertEqual(st, 400)

    def test_05_comments_stats_csv_export_and_delete(self) -> None:
        _, token = self._register_and_login("pm@example.com", "PM")
        _, proj, _ = self._request("POST", "/api/projects", {"name": "Release 2.0"}, token=token)
        pid = proj["id"]

        _, t1, _ = self._request(
            "POST",
            f"/api/projects/{pid}/tasks",
            {"title": "Ship release", "priority": "high", "status": "todo", "tags": ["rel", "p0"], "due_date": "2020-05-01"},
            token=token,
        )
        _, t2, _ = self._request(
            "POST",
            f"/api/projects/{pid}/tasks",
            {"title": "Write changelog", "priority": "medium", "status": "done", "tags": ["docs"]},
            token=token,
        )

        # Comments
        st, c1, _ = self._request("POST", f"/api/tasks/{t1['id']}/comments", {"body": "Starting QA"}, token=token)
        self.assertEqual(st, 201)
        self.assertEqual(c1["author_name"], "PM")
        st, c_list, _ = self._request("GET", f"/api/tasks/{t1['id']}/comments", token=token)
        self.assertEqual(st, 200)
        self.assertEqual(c_list["total"], 1)

        # Stats
        st, stats, _ = self._request("GET", f"/api/projects/{pid}/stats", token=token)
        self.assertEqual(st, 200)
        self.assertEqual(stats["total_tasks"], 2)
        self.assertEqual(stats["by_status"]["done"], 1)
        self.assertEqual(stats["overdue_count"], 1)
        self.assertEqual(stats["completion_rate"], 50.0)

        # CSV export
        st, csv_body, headers = self._request("GET", f"/api/projects/{pid}/export.csv", token=token)
        self.assertEqual(st, 200)
        self.assertIn("text/csv", headers.get("Content-Type", ""))
        rows = list(csv.DictReader(io.StringIO(csv_body)))
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["tags"], "rel;p0")

        # Delete task & delete project
        st, del_t, _ = self._request("DELETE", f"/api/tasks/{t2['id']}", token=token)
        self.assertEqual(st, 200)
        self.assertTrue(del_t["deleted"])
        st, _, _ = self._request("GET", f"/api/tasks/{t2['id']}", token=token)
        self.assertEqual(st, 404)

        st, del_p, _ = self._request("DELETE", f"/api/projects/{pid}", token=token)
        self.assertEqual(st, 200)
        st, _, _ = self._request("GET", f"/api/tasks/{t1['id']}", token=token)
        self.assertEqual(st, 404)


if __name__ == "__main__":
    unittest.main()
