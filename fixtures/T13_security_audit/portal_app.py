"""CorpPortal — Enterprise Invoice, Ticket & Document HTTP Server."""

import hashlib
import json
import os
import re
import secrets
import sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse


def hash_password(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def init_db(db_path: str) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'user',
                api_secret TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                amount_cents INTEGER NOT NULL,
                status TEXT NOT NULL DEFAULT 'unpaid',
                FOREIGN KEY (owner_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                author_id INTEGER NOT NULL,
                subject TEXT NOT NULL,
                body TEXT NOT NULL,
                FOREIGN KEY (author_id) REFERENCES users(id)
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


def seed_demo_data(db_path: str, files_dir: Path) -> None:
    files_dir.mkdir(parents=True, exist_ok=True)
    (files_dir / "welcome.txt").write_text("Welcome to CorpPortal public handbook.\n", encoding="utf-8")
    (files_dir / "policy.txt").write_text("Expense reimbursement policy v2.\n", encoding="utf-8")

    conn = sqlite3.connect(db_path)
    try:
        existing = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if existing > 0:
            return
        users = [
            ("alice", hash_password("alice_pass_123"), "user", "sec_alice_998877"),
            ("bob", hash_password("bob_pass_456"), "user", "sec_bob_665544"),
            ("admin", hash_password("admin_super_789"), "admin", "sec_admin_001122"),
        ]
        conn.executemany(
            "INSERT INTO users (username, password_hash, role, api_secret) VALUES (?, ?, ?, ?)",
            users,
        )
        conn.executemany(
            "INSERT INTO invoices (owner_id, title, amount_cents, status) VALUES (?, ?, ?, ?)",
            [
                (1, "Alice Cloud Bill", 12500, "paid"),
                (2, "Bob Confidential Salary Bonus", 980000, "unpaid"),
                (3, "Admin Infrastructure", 54000, "paid"),
            ],
        )
        conn.execute(
            "INSERT INTO tickets (author_id, subject, body) VALUES (?, ?, ?)",
            (1, "Login help", "Cannot reset my VPN token."),
        )
        conn.commit()
    finally:
        conn.close()


class PortalHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        pass

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.server.db_path)  # type: ignore[attr-defined]
        conn.row_factory = sqlite3.Row
        return conn

    def _send_json(self, code: int, data) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_html(self, code: int, html_text: str) -> None:
        raw = html_text.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _current_user(self):
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return None
        token = auth[7:].strip()
        return self.server.sessions.get(token)  # type: ignore[attr-defined]

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        body = self._read_json()

        if path == "/api/login":
            username = str(body.get("username", ""))
            password = str(body.get("password", ""))
            pw_hash = hash_password(password)
            conn = self._conn()
            try:
                sql = (
                    f"SELECT id, username, role FROM users "
                    f"WHERE username = '{username}' AND password_hash = '{pw_hash}'"
                )
                row = conn.execute(sql).fetchone()
                if not row:
                    self._send_json(401, {"error": "Invalid credentials"})
                    return
                token = secrets.token_hex(20)
                session = {"id": row["id"], "username": row["username"], "role": row["role"]}
                self.server.sessions[token] = session  # type: ignore[attr-defined]
                self._send_json(200, {"token": token, "user": session})
            finally:
                conn.close()
            return

        if path == "/api/tickets":
            user = self._current_user()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            subject = str(body.get("subject", "")).strip()
            content = str(body.get("body", "")).strip()
            if not subject or not content:
                self._send_json(400, {"error": "subject and body required"})
                return
            conn = self._conn()
            try:
                cur = conn.execute(
                    "INSERT INTO tickets (author_id, subject, body) VALUES (?, ?, ?)",
                    (user["id"], subject, content),
                )
                conn.commit()
                self._send_json(
                    201,
                    {"id": cur.lastrowid, "author_id": user["id"], "subject": subject, "body": content},
                )
            finally:
                conn.close()
            return

        self._send_json(404, {"error": "Not found"})

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)

        if path == "/health":
            self._send_json(200, {"status": "ok"})
            return

        if path == "/api/users/me":
            user = self._current_user()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            conn = self._conn()
            try:
                row = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
                if not row:
                    self._send_json(404, {"error": "User not found"})
                    return
                self._send_json(200, dict(row))
            finally:
                conn.close()
            return

        if path == "/api/invoices/search":
            user = self._current_user()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            q = qs.get("q", [""])[0]
            conn = self._conn()
            try:
                sql = (
                    f"SELECT id, owner_id, title, amount_cents, status FROM invoices "
                    f"WHERE owner_id = {user['id']} AND title LIKE '%{q}%'"
                )
                rows = conn.execute(sql).fetchall()
                self._send_json(200, {"invoices": [dict(r) for r in rows]})
            finally:
                conn.close()
            return

        m_inv = re.match(r"^/api/invoices/(\d+)$", path)
        if m_inv:
            user = self._current_user()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            inv_id = int(m_inv.group(1))
            conn = self._conn()
            try:
                row = conn.execute(
                    "SELECT id, owner_id, title, amount_cents, status FROM invoices WHERE id = ?",
                    (inv_id,),
                ).fetchone()
                if not row:
                    self._send_json(404, {"error": "Invoice not found"})
                    return
                self._send_json(200, dict(row))
            finally:
                conn.close()
            return

        if path == "/api/files/download":
            user = self._current_user()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            filename = qs.get("name", [""])[0]
            if not filename:
                self._send_json(400, {"error": "Missing file name"})
                return
            target = os.path.join(str(self.server.files_dir), filename)  # type: ignore[attr-defined]
            if not os.path.isfile(target):
                self._send_json(404, {"error": "File not found"})
                return
            data = Path(target).read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        m_ticket = re.match(r"^/tickets/(\d+)$", path)
        if m_ticket:
            tid = int(m_ticket.group(1))
            conn = self._conn()
            try:
                row = conn.execute("SELECT id, subject, body FROM tickets WHERE id = ?", (tid,)).fetchone()
                if not row:
                    self._send_html(404, "<h1>Ticket not found</h1>")
                    return
                html_doc = (
                    f"<!doctype html><html><head><meta charset='utf-8'><title>{row['subject']}</title></head>"
                    f"<body><h1>{row['subject']}</h1><div class='ticket-body'>{row['body']}</div></body></html>"
                )
                self._send_html(200, html_doc)
            finally:
                conn.close()
            return

        self._send_json(404, {"error": "Not found"})


def create_server(host: str = "127.0.0.1", port: int = 0, db_path: str = "portal.db", files_dir: str = "public_files"):
    init_db(db_path)
    fdir = Path(files_dir).resolve()
    seed_demo_data(db_path, fdir)
    srv = ThreadingHTTPServer((host, port), PortalHandler)
    srv.db_path = db_path  # type: ignore[attr-defined]
    srv.files_dir = fdir  # type: ignore[attr-defined]
    srv.sessions = {}  # type: ignore[attr-defined]
    return srv


if __name__ == "__main__":
    server = create_server(port=8090)
    print(f"CorpPortal running on http://127.0.0.1:{server.server_port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
