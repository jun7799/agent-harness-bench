"""Monolithic Legacy TaskTracker API Server.

Historically accumulated auth, project management, tasks, comments,
statistics, CSV export, SQL queries, and HTTP routing in a single file.
"""

import argparse
import csv
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

# Global mutable runtime state
DB_PATH = "tracker.db"
TOKENS = {}  # token -> {"user_id": int, "email": str, "role": str, "exp": float}
LOCK = threading.RLock()
ALLOWED_STATUSES = ("todo", "in_progress", "review", "done")
ALLOWED_PRIORITIES = ("low", "medium", "high", "urgent")
PRIORITY_WEIGHT = {"low": 1, "medium": 2, "high": 3, "urgent": 4}
TOKEN_TTL_SECONDS = 86400
PASSWORD_SALT = "legacy_static_pepper_v1"
MAX_BODY_BYTES = 1024 * 1024


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def hash_password(raw_pw):
    return hashlib.pbkdf2_hmac(
        "sha256",
        raw_pw.encode("utf-8"),
        PASSWORD_SALT.encode("utf-8"),
        10000,
    ).hex()


def verify_password(raw_pw, hashed):
    return hmac.compare_digest(hash_password(raw_pw), hashed)


def get_conn(db_path=None):
    path = db_path or DB_PATH
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path=None):
    conn = get_conn(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'member',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS projects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                archived INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'todo',
                priority TEXT NOT NULL DEFAULT 'medium',
                assignee_id INTEGER,
                tags TEXT NOT NULL DEFAULT '[]',
                due_date TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE,
                FOREIGN KEY (assignee_id) REFERENCES users(id) ON DELETE SET NULL
            );

            CREATE TABLE IF NOT EXISTS comments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id INTEGER NOT NULL,
                author_id INTEGER NOT NULL,
                body TEXT NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE CASCADE,
                FOREIGN KEY (author_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )
        conn.commit()
    finally:
        conn.close()


class LegacyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format, *args):
        # Suppress noisy stdout during automated test runs
        pass

    def _send_json(self, status_code, payload):
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_csv(self, status_code, filename, csv_text):
        raw = csv_text.encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _read_json_body(self):
        length_str = self.headers.get("Content-Length", "0")
        try:
            length = int(length_str)
        except ValueError:
            return None, "Invalid Content-Length header"
        if length < 0 or length > MAX_BODY_BYTES:
            return None, "Request body too large"
        if length == 0:
            return {}, None
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except Exception:
            return None, "Invalid JSON payload"
        if not isinstance(data, dict):
            return None, "JSON body must be an object"
        return data, None

    def _authenticate(self):
        auth_header = self.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return None
        token = auth_header[7:].strip()
        with LOCK:
            session = TOKENS.get(token)
            if not session:
                return None
            if time.time() > session["exp"]:
                TOKENS.pop(token, None)
                return None
            return dict(session)

    def _db_path(self):
        return getattr(self.server, "db_path", DB_PATH)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        qs = parse_qs(parsed.query)

        if path == "/health":
            self._send_json(200, {"status": "ok", "service": "tasktracker", "version": "1.0.0"})
            return

        if path == "/api/auth/me":
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            conn = get_conn(self._db_path())
            try:
                row = conn.execute(
                    "SELECT id, email, name, role, created_at FROM users WHERE id = ?",
                    (user["user_id"],),
                ).fetchone()
                if not row:
                    self._send_json(404, {"error": "User not found"})
                    return
                self._send_json(200, dict(row))
            finally:
                conn.close()
            return

        if path == "/api/projects":
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            include_archived = qs.get("include_archived", ["0"])[0] in ("1", "true", "yes")
            conn = get_conn(self._db_path())
            try:
                if include_archived:
                    rows = conn.execute(
                        "SELECT id, owner_id, name, description, archived, created_at FROM projects WHERE owner_id = ? ORDER BY id ASC",
                        (user["user_id"],),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        "SELECT id, owner_id, name, description, archived, created_at FROM projects WHERE owner_id = ? AND archived = 0 ORDER BY id ASC",
                        (user["user_id"],),
                    ).fetchall()
                projects = []
                for r in rows:
                    d = dict(r)
                    d["archived"] = bool(d["archived"])
                    projects.append(d)
                self._send_json(200, {"projects": projects, "total": len(projects)})
            finally:
                conn.close()
            return

        m_proj = re.match(r"^/api/projects/(\d+)$", path)
        if m_proj:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            proj_id = int(m_proj.group(1))
            conn = get_conn(self._db_path())
            try:
                row = conn.execute(
                    "SELECT id, owner_id, name, description, archived, created_at FROM projects WHERE id = ?",
                    (proj_id,),
                ).fetchone()
                if not row:
                    self._send_json(404, {"error": "Project not found"})
                    return
                if row["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return
                d = dict(row)
                d["archived"] = bool(d["archived"])
                self._send_json(200, d)
            finally:
                conn.close()
            return

        m_proj_tasks = re.match(r"^/api/projects/(\d+)/tasks$", path)
        if m_proj_tasks:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            proj_id = int(m_proj_tasks.group(1))
            status_filter = qs.get("status", [None])[0]
            priority_filter = qs.get("priority", [None])[0]
            tag_filter = qs.get("tag", [None])[0]
            keyword = qs.get("q", [None])[0]
            sort_by = qs.get("sort", ["id"])[0]

            if status_filter and status_filter not in ALLOWED_STATUSES:
                self._send_json(400, {"error": "Invalid status filter"})
                return
            if priority_filter and priority_filter not in ALLOWED_PRIORITIES:
                self._send_json(400, {"error": "Invalid priority filter"})
                return

            conn = get_conn(self._db_path())
            try:
                proj = conn.execute("SELECT id, owner_id FROM projects WHERE id = ?", (proj_id,)).fetchone()
                if not proj:
                    self._send_json(404, {"error": "Project not found"})
                    return
                if proj["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return

                sql = "SELECT * FROM tasks WHERE project_id = ?"
                params = [proj_id]
                if status_filter:
                    sql += " AND status = ?"
                    params.append(status_filter)
                if priority_filter:
                    sql += " AND priority = ?"
                    params.append(priority_filter)
                if keyword:
                    sql += " AND (LOWER(title) LIKE ? OR LOWER(description) LIKE ?)"
                    pat = f"%{keyword.lower()}%"
                    params.extend([pat, pat])

                rows = conn.execute(sql, params).fetchall()
                tasks = []
                for r in rows:
                    item = dict(r)
                    try:
                        item["tags"] = json.loads(item["tags"])
                    except Exception:
                        item["tags"] = []
                    if tag_filter and tag_filter not in item["tags"]:
                        continue
                    tasks.append(item)

                if sort_by == "priority":
                    tasks.sort(key=lambda t: (-PRIORITY_WEIGHT.get(t["priority"], 0), t["id"]))
                elif sort_by == "due_date":
                    tasks.sort(key=lambda t: (t["due_date"] is None, t["due_date"] or "", t["id"]))
                else:
                    tasks.sort(key=lambda t: t["id"])

                self._send_json(200, {"tasks": tasks, "total": len(tasks)})
            finally:
                conn.close()
            return

        m_stats = re.match(r"^/api/projects/(\d+)/stats$", path)
        if m_stats:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            proj_id = int(m_stats.group(1))
            conn = get_conn(self._db_path())
            try:
                proj = conn.execute("SELECT id, owner_id, name FROM projects WHERE id = ?", (proj_id,)).fetchone()
                if not proj:
                    self._send_json(404, {"error": "Project not found"})
                    return
                if proj["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return

                rows = conn.execute("SELECT status, priority, due_date FROM tasks WHERE project_id = ?", (proj_id,)).fetchall()
                by_status = {s: 0 for s in ALLOWED_STATUSES}
                by_priority = {p: 0 for p in ALLOWED_PRIORITIES}
                overdue = 0
                today_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
                for r in rows:
                    if r["status"] in by_status:
                        by_status[r["status"]] += 1
                    if r["priority"] in by_priority:
                        by_priority[r["priority"]] += 1
                    if r["due_date"] and r["status"] != "done" and r["due_date"] < today_str:
                        overdue += 1
                total = len(rows)
                completion_rate = round((by_status["done"] / total) * 100.0, 2) if total > 0 else 0.0
                self._send_json(
                    200,
                    {
                        "project_id": proj_id,
                        "project_name": proj["name"],
                        "total_tasks": total,
                        "by_status": by_status,
                        "by_priority": by_priority,
                        "overdue_count": overdue,
                        "completion_rate": completion_rate,
                    },
                )
            finally:
                conn.close()
            return

        m_export = re.match(r"^/api/projects/(\d+)/export\.csv$", path)
        if m_export:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            proj_id = int(m_export.group(1))
            conn = get_conn(self._db_path())
            try:
                proj = conn.execute("SELECT id, owner_id FROM projects WHERE id = ?", (proj_id,)).fetchone()
                if not proj:
                    self._send_json(404, {"error": "Project not found"})
                    return
                if proj["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return
                rows = conn.execute(
                    "SELECT id, title, status, priority, tags, due_date, created_at FROM tasks WHERE project_id = ? ORDER BY id ASC",
                    (proj_id,),
                ).fetchall()
                buf = io.StringIO()
                writer = csv.writer(buf)
                writer.writerow(["id", "title", "status", "priority", "tags", "due_date", "created_at"])
                for r in rows:
                    try:
                        tag_list = json.loads(r["tags"])
                    except Exception:
                        tag_list = []
                    writer.writerow(
                        [
                            r["id"],
                            r["title"],
                            r["status"],
                            r["priority"],
                            ";".join(tag_list),
                            r["due_date"] or "",
                            r["created_at"],
                        ]
                    )
                self._send_csv(200, f"project_{proj_id}_tasks.csv", buf.getvalue())
            finally:
                conn.close()
            return

        m_task = re.match(r"^/api/tasks/(\d+)$", path)
        if m_task:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            task_id = int(m_task.group(1))
            conn = get_conn(self._db_path())
            try:
                row = conn.execute(
                    """
                    SELECT t.*, p.owner_id
                    FROM tasks t
                    JOIN projects p ON p.id = t.project_id
                    WHERE t.id = ?
                    """,
                    (task_id,),
                ).fetchone()
                if not row:
                    self._send_json(404, {"error": "Task not found"})
                    return
                if row["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return
                item = dict(row)
                item.pop("owner_id", None)
                try:
                    item["tags"] = json.loads(item["tags"])
                except Exception:
                    item["tags"] = []
                self._send_json(200, item)
            finally:
                conn.close()
            return

        m_comments = re.match(r"^/api/tasks/(\d+)/comments$", path)
        if m_comments:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            task_id = int(m_comments.group(1))
            conn = get_conn(self._db_path())
            try:
                row = conn.execute(
                    "SELECT t.id, p.owner_id FROM tasks t JOIN projects p ON p.id = t.project_id WHERE t.id = ?",
                    (task_id,),
                ).fetchone()
                if not row:
                    self._send_json(404, {"error": "Task not found"})
                    return
                if row["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return
                c_rows = conn.execute(
                    """
                    SELECT c.id, c.task_id, c.author_id, u.name AS author_name, c.body, c.created_at
                    FROM comments c
                    JOIN users u ON u.id = c.author_id
                    WHERE c.task_id = ?
                    ORDER BY c.id ASC
                    """,
                    (task_id,),
                ).fetchall()
                comments = [dict(r) for r in c_rows]
                self._send_json(200, {"comments": comments, "total": len(comments)})
            finally:
                conn.close()
            return

        self._send_json(404, {"error": "Route not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        data, err = self._read_json_body()
        if err:
            self._send_json(400, {"error": err})
            return

        if path == "/api/auth/register":
            email = str(data.get("email", "")).strip().lower()
            name = str(data.get("name", "")).strip()
            password = str(data.get("password", ""))
            role = str(data.get("role", "member")).strip()
            if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                self._send_json(400, {"error": "Invalid email"})
                return
            if len(name) < 1 or len(name) > 80:
                self._send_json(400, {"error": "Name must be 1..80 characters"})
                return
            if len(password) < 6:
                self._send_json(400, {"error": "Password must be at least 6 characters"})
                return
            if role not in ("member", "admin"):
                self._send_json(400, {"error": "Invalid role"})
                return

            conn = get_conn(self._db_path())
            try:
                existing = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
                if existing:
                    self._send_json(409, {"error": "Email already registered"})
                    return
                created_at = now_iso()
                cur = conn.execute(
                    "INSERT INTO users (email, name, password_hash, role, created_at) VALUES (?, ?, ?, ?, ?)",
                    (email, name, hash_password(password), role, created_at),
                )
                conn.commit()
                self._send_json(
                    201,
                    {
                        "id": cur.lastrowid,
                        "email": email,
                        "name": name,
                        "role": role,
                        "created_at": created_at,
                    },
                )
            finally:
                conn.close()
            return

        if path == "/api/auth/login":
            email = str(data.get("email", "")).strip().lower()
            password = str(data.get("password", ""))
            conn = get_conn(self._db_path())
            try:
                row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
                if not row or not verify_password(password, row["password_hash"]):
                    self._send_json(401, {"error": "Invalid email or password"})
                    return
                token = secrets.token_hex(24)
                with LOCK:
                    TOKENS[token] = {
                        "user_id": row["id"],
                        "email": row["email"],
                        "role": row["role"],
                        "exp": time.time() + TOKEN_TTL_SECONDS,
                    }
                self._send_json(
                    200,
                    {
                        "token": token,
                        "user": {
                            "id": row["id"],
                            "email": row["email"],
                            "name": row["name"],
                            "role": row["role"],
                        },
                    },
                )
            finally:
                conn.close()
            return

        if path == "/api/projects":
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            name = str(data.get("name", "")).strip()
            description = str(data.get("description", "")).strip()
            if not name or len(name) > 120:
                self._send_json(400, {"error": "Project name must be 1..120 characters"})
                return
            conn = get_conn(self._db_path())
            try:
                created_at = now_iso()
                cur = conn.execute(
                    "INSERT INTO projects (owner_id, name, description, archived, created_at) VALUES (?, ?, ?, 0, ?)",
                    (user["user_id"], name, description, created_at),
                )
                conn.commit()
                self._send_json(
                    201,
                    {
                        "id": cur.lastrowid,
                        "owner_id": user["user_id"],
                        "name": name,
                        "description": description,
                        "archived": False,
                        "created_at": created_at,
                    },
                )
            finally:
                conn.close()
            return

        m_proj_tasks = re.match(r"^/api/projects/(\d+)/tasks$", path)
        if m_proj_tasks:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            proj_id = int(m_proj_tasks.group(1))
            title = str(data.get("title", "")).strip()
            description = str(data.get("description", "")).strip()
            status = str(data.get("status", "todo")).strip()
            priority = str(data.get("priority", "medium")).strip()
            tags = data.get("tags", [])
            due_date = data.get("due_date")
            assignee_id = data.get("assignee_id")

            if not title or len(title) > 200:
                self._send_json(400, {"error": "Task title must be 1..200 characters"})
                return
            if status not in ALLOWED_STATUSES:
                self._send_json(400, {"error": "Invalid task status"})
                return
            if priority not in ALLOWED_PRIORITIES:
                self._send_json(400, {"error": "Invalid task priority"})
                return
            if not isinstance(tags, list) or not all(isinstance(t, str) and t.strip() for t in tags):
                self._send_json(400, {"error": "tags must be a list of non-empty strings"})
                return
            cleaned_tags = [t.strip() for t in tags]
            if due_date is not None:
                if not isinstance(due_date, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", due_date):
                    self._send_json(400, {"error": "due_date must be YYYY-MM-DD"})
                    return

            conn = get_conn(self._db_path())
            try:
                proj = conn.execute("SELECT id, owner_id, archived FROM projects WHERE id = ?", (proj_id,)).fetchone()
                if not proj:
                    self._send_json(404, {"error": "Project not found"})
                    return
                if proj["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return
                if proj["archived"]:
                    self._send_json(400, {"error": "Cannot create tasks in archived project"})
                    return
                if assignee_id is not None:
                    u_row = conn.execute("SELECT id FROM users WHERE id = ?", (assignee_id,)).fetchone()
                    if not u_row:
                        self._send_json(400, {"error": "Assignee user does not exist"})
                        return

                ts = now_iso()
                cur = conn.execute(
                    """
                    INSERT INTO tasks
                    (project_id, title, description, status, priority, assignee_id, tags, due_date, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        proj_id,
                        title,
                        description,
                        status,
                        priority,
                        assignee_id,
                        json.dumps(cleaned_tags, ensure_ascii=False),
                        due_date,
                        ts,
                        ts,
                    ),
                )
                conn.commit()
                self._send_json(
                    201,
                    {
                        "id": cur.lastrowid,
                        "project_id": proj_id,
                        "title": title,
                        "description": description,
                        "status": status,
                        "priority": priority,
                        "assignee_id": assignee_id,
                        "tags": cleaned_tags,
                        "due_date": due_date,
                        "created_at": ts,
                        "updated_at": ts,
                    },
                )
            finally:
                conn.close()
            return

        m_comments = re.match(r"^/api/tasks/(\d+)/comments$", path)
        if m_comments:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            task_id = int(m_comments.group(1))
            body = str(data.get("body", "")).strip()
            if not body or len(body) > 2000:
                self._send_json(400, {"error": "Comment body must be 1..2000 characters"})
                return
            conn = get_conn(self._db_path())
            try:
                row = conn.execute(
                    "SELECT t.id, p.owner_id FROM tasks t JOIN projects p ON p.id = t.project_id WHERE t.id = ?",
                    (task_id,),
                ).fetchone()
                if not row:
                    self._send_json(404, {"error": "Task not found"})
                    return
                if row["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return
                ts = now_iso()
                cur = conn.execute(
                    "INSERT INTO comments (task_id, author_id, body, created_at) VALUES (?, ?, ?, ?)",
                    (task_id, user["user_id"], body, ts),
                )
                conn.commit()
                author = conn.execute("SELECT name FROM users WHERE id = ?", (user["user_id"],)).fetchone()
                self._send_json(
                    201,
                    {
                        "id": cur.lastrowid,
                        "task_id": task_id,
                        "author_id": user["user_id"],
                        "author_name": author["name"] if author else "",
                        "body": body,
                        "created_at": ts,
                    },
                )
            finally:
                conn.close()
            return

        self._send_json(404, {"error": "Route not found"})

    def do_PATCH(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        data, err = self._read_json_body()
        if err:
            self._send_json(400, {"error": err})
            return

        m_proj = re.match(r"^/api/projects/(\d+)$", path)
        if m_proj:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            proj_id = int(m_proj.group(1))
            conn = get_conn(self._db_path())
            try:
                row = conn.execute("SELECT * FROM projects WHERE id = ?", (proj_id,)).fetchone()
                if not row:
                    self._send_json(404, {"error": "Project not found"})
                    return
                if row["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return
                name = row["name"]
                description = row["description"]
                archived = row["archived"]
                if "name" in data:
                    name = str(data["name"]).strip()
                    if not name or len(name) > 120:
                        self._send_json(400, {"error": "Project name must be 1..120 characters"})
                        return
                if "description" in data:
                    description = str(data["description"]).strip()
                if "archived" in data:
                    if not isinstance(data["archived"], bool):
                        self._send_json(400, {"error": "archived must be boolean"})
                        return
                    archived = 1 if data["archived"] else 0

                conn.execute(
                    "UPDATE projects SET name = ?, description = ?, archived = ? WHERE id = ?",
                    (name, description, archived, proj_id),
                )
                conn.commit()
                self._send_json(
                    200,
                    {
                        "id": proj_id,
                        "owner_id": row["owner_id"],
                        "name": name,
                        "description": description,
                        "archived": bool(archived),
                        "created_at": row["created_at"],
                    },
                )
            finally:
                conn.close()
            return

        m_task = re.match(r"^/api/tasks/(\d+)$", path)
        if m_task:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            task_id = int(m_task.group(1))
            conn = get_conn(self._db_path())
            try:
                row = conn.execute(
                    "SELECT t.*, p.owner_id FROM tasks t JOIN projects p ON p.id = t.project_id WHERE t.id = ?",
                    (task_id,),
                ).fetchone()
                if not row:
                    self._send_json(404, {"error": "Task not found"})
                    return
                if row["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return

                title = row["title"]
                description = row["description"]
                status = row["status"]
                priority = row["priority"]
                assignee_id = row["assignee_id"]
                tags = json.loads(row["tags"]) if row["tags"] else []
                due_date = row["due_date"]

                if "title" in data:
                    title = str(data["title"]).strip()
                    if not title or len(title) > 200:
                        self._send_json(400, {"error": "Task title must be 1..200 characters"})
                        return
                if "description" in data:
                    description = str(data["description"]).strip()
                if "status" in data:
                    status = str(data["status"]).strip()
                    if status not in ALLOWED_STATUSES:
                        self._send_json(400, {"error": "Invalid task status"})
                        return
                if "priority" in data:
                    priority = str(data["priority"]).strip()
                    if priority not in ALLOWED_PRIORITIES:
                        self._send_json(400, {"error": "Invalid task priority"})
                        return
                if "tags" in data:
                    raw_tags = data["tags"]
                    if not isinstance(raw_tags, list) or not all(isinstance(t, str) and t.strip() for t in raw_tags):
                        self._send_json(400, {"error": "tags must be a list of non-empty strings"})
                        return
                    tags = [t.strip() for t in raw_tags]
                if "due_date" in data:
                    due_date = data["due_date"]
                    if due_date is not None and (
                        not isinstance(due_date, str) or not re.match(r"^\d{4}-\d{2}-\d{2}$", due_date)
                    ):
                        self._send_json(400, {"error": "due_date must be YYYY-MM-DD"})
                        return
                if "assignee_id" in data:
                    assignee_id = data["assignee_id"]
                    if assignee_id is not None:
                        u_row = conn.execute("SELECT id FROM users WHERE id = ?", (assignee_id,)).fetchone()
                        if not u_row:
                            self._send_json(400, {"error": "Assignee user does not exist"})
                            return

                ts = now_iso()
                conn.execute(
                    """
                    UPDATE tasks
                    SET title = ?, description = ?, status = ?, priority = ?, assignee_id = ?, tags = ?, due_date = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        title,
                        description,
                        status,
                        priority,
                        assignee_id,
                        json.dumps(tags, ensure_ascii=False),
                        due_date,
                        ts,
                        task_id,
                    ),
                )
                conn.commit()
                self._send_json(
                    200,
                    {
                        "id": task_id,
                        "project_id": row["project_id"],
                        "title": title,
                        "description": description,
                        "status": status,
                        "priority": priority,
                        "assignee_id": assignee_id,
                        "tags": tags,
                        "due_date": due_date,
                        "created_at": row["created_at"],
                        "updated_at": ts,
                    },
                )
            finally:
                conn.close()
            return

        self._send_json(404, {"error": "Route not found"})

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"

        m_proj = re.match(r"^/api/projects/(\d+)$", path)
        if m_proj:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            proj_id = int(m_proj.group(1))
            conn = get_conn(self._db_path())
            try:
                row = conn.execute("SELECT id, owner_id FROM projects WHERE id = ?", (proj_id,)).fetchone()
                if not row:
                    self._send_json(404, {"error": "Project not found"})
                    return
                if row["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return
                conn.execute("DELETE FROM projects WHERE id = ?", (proj_id,))
                conn.commit()
                self._send_json(200, {"deleted": True, "id": proj_id})
            finally:
                conn.close()
            return

        m_task = re.match(r"^/api/tasks/(\d+)$", path)
        if m_task:
            user = self._authenticate()
            if not user:
                self._send_json(401, {"error": "Unauthorized"})
                return
            task_id = int(m_task.group(1))
            conn = get_conn(self._db_path())
            try:
                row = conn.execute(
                    "SELECT t.id, p.owner_id FROM tasks t JOIN projects p ON p.id = t.project_id WHERE t.id = ?",
                    (task_id,),
                ).fetchone()
                if not row:
                    self._send_json(404, {"error": "Task not found"})
                    return
                if row["owner_id"] != user["user_id"] and user["role"] != "admin":
                    self._send_json(403, {"error": "Forbidden"})
                    return
                conn.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
                conn.commit()
                self._send_json(200, {"deleted": True, "id": task_id})
            finally:
                conn.close()
            return

        self._send_json(404, {"error": "Route not found"})


def create_server(host="127.0.0.1", port=0, db_path=None):
    global DB_PATH
    actual_db = db_path or DB_PATH
    DB_PATH = actual_db
    init_db(actual_db)
    server = ThreadingHTTPServer((host, port), LegacyHandler)
    server.db_path = actual_db
    return server


def main():
    parser = argparse.ArgumentParser(description="Legacy TaskTracker HTTP API")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--db", default="tracker.db")
    args = parser.parse_args()

    srv = create_server(host=args.host, port=args.port, db_path=args.db)
    print(f"TaskTracker API listening on http://{args.host}:{srv.server_port} (db={args.db})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
