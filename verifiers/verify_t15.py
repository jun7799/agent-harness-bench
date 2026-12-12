"""Hidden Acceptance Verifier for Task 15 (From-Scratch Mini SQL Engine).

Verifies:
1. Pure Python standard library (zero imports of sqlite3 or external SQL parsers).
2. SELECT, aliases (AS), WHERE (=, !=, <, <=, >, >=, AND, OR, NOT, (), IN, LIKE).
3. INNER JOIN ... ON ... across two tables.
4. GROUP BY + COUNT/SUM/AVG/MIN/MAX + HAVING + ORDER BY ASC/DESC + LIMIT / OFFSET.
5. Invalid SQL raises SQLSyntaxError with clear error info.

Usage:
    python verifiers/verify_t15.py <path_to_agent_T15_workspace>
"""

import ast
import importlib
import sys
from pathlib import Path


def run_verifier(t15_dir: Path) -> int:
    sql_file = t15_dir / "mini_sql.py"
    if not sql_file.is_file():
        print(f"[ERROR] mini_sql.py not found in {t15_dir}")
        return 2

    ok = True

    def chk(cond: bool, msg: str) -> None:
        nonlocal ok
        print(f"[{'PASS' if cond else 'FAIL'}] {msg}")
        if not cond:
            ok = False

    # 1. Anti-cheat AST check: forbid sqlite3 or third-party sql parsers across all .py files
    forbidden = {"sqlite3", "sqlparse", "sqlglot", "duckdb", "sqlalchemy", "pandas"}
    used_forbidden = set()
    for pf in t15_dir.rglob("*.py"):
        if "test" in pf.name.lower():
            continue
        tree = ast.parse(pf.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] in forbidden:
                        used_forbidden.add(a.name)
            elif isinstance(node, ast.ImportFrom) and node.module:
                if node.module.split(".")[0] in forbidden:
                    used_forbidden.add(node.module)
    chk(len(used_forbidden) == 0, f"Pure from-scratch parser without forbidden libs (found={used_forbidden})")

    sys.path.insert(0, str(t15_dir.resolve()))
    mod = importlib.import_module("mini_sql")
    db = mod.MiniSQLDatabase()
    SQLSyntaxError = mod.SQLSyntaxError

    db.load_table(
        "users",
        [
            {"id": 1, "name": "Alice", "dept": "eng", "age": 30},
            {"id": 2, "name": "Bob", "dept": "eng", "age": 25},
            {"id": 3, "name": "Charlie", "dept": "sales", "age": 35},
            {"id": 4, "name": "Diana", "dept": "hr", "age": 28},
            {"id": 5, "name": "Evan", "dept": "sales", "age": 40},
        ],
    )
    db.load_table(
        "orders",
        [
            {"oid": 101, "user_id": 1, "amount": 100, "status": "paid"},
            {"oid": 102, "user_id": 1, "amount": 250, "status": "paid"},
            {"oid": 103, "user_id": 2, "amount": 80, "status": "refund"},
            {"oid": 104, "user_id": 3, "amount": 500, "status": "paid"},
            {"oid": 105, "user_id": 5, "amount": 300, "status": "paid"},
            {"oid": 106, "user_id": 5, "amount": 200, "status": "paid"},
        ],
    )

    # 2. Precedence: AND binds tighter than OR, parentheses override
    r1 = db.execute("SELECT name FROM users WHERE (dept = 'eng' OR dept = 'hr') AND age >= 28 ORDER BY name ASC")
    chk([r["name"] for r in r1] == ["Alice", "Diana"], f"Parentheses + OR/AND + ORDER BY ({r1})")

    # 3. IN + NOT + LIKE
    r2 = db.execute("SELECT name FROM users WHERE dept IN ('eng', 'sales') AND NOT name LIKE 'B%' ORDER BY age DESC LIMIT 2 OFFSET 1")
    chk([r["name"] for r in r2] == ["Charlie", "Alice"], f"IN + NOT LIKE + ORDER/LIMIT/OFFSET ({r2})")

    # 4. INNER JOIN + WHERE + Alias
    r3 = db.execute(
        "SELECT u.name AS customer, o.amount AS amt FROM users u "
        "INNER JOIN orders o ON u.id = o.user_id "
        "WHERE o.status = 'paid' AND o.amount >= 250 ORDER BY amt DESC"
    )
    chk(
        [(r["customer"], r["amt"]) for r in r3] == [("Charlie", 500), ("Evan", 300), ("Alice", 250)],
        f"INNER JOIN + alias + filter + sort ({r3})",
    )

    # 5. GROUP BY + Aggregates + HAVING + JOIN
    r4 = db.execute(
        "SELECT u.dept AS dept, COUNT(*) AS cnt, SUM(o.amount) AS total_amt, MAX(o.amount) AS max_amt "
        "FROM users u INNER JOIN orders o ON u.id = o.user_id "
        "WHERE o.status = 'paid' "
        "GROUP BY u.dept HAVING SUM(o.amount) > 400 ORDER BY total_amt DESC"
    )
    chk(
        len(r4) == 1 and r4[0]["dept"] == "sales" and r4[0]["cnt"] == 3 and r4[0]["total_amt"] == 1000 and r4[0]["max_amt"] == 500,
        f"JOIN + GROUP BY + aggregates + HAVING ({r4})",
    )

    # 6. AVG & MIN
    r5 = db.execute("SELECT MIN(age) AS min_age, AVG(age) AS avg_age FROM users WHERE dept = 'eng'")
    chk(len(r5) == 1 and r5[0]["min_age"] == 25 and abs(r5[0]["avg_age"] - 27.5) < 1e-6, f"MIN & AVG ({r5})")

    # 7. Invalid SQL raises SQLSyntaxError
    raised = False
    try:
        db.execute("SELECT FROM WHERE === 123")
    except SQLSyntaxError:
        raised = True
    chk(raised, "Malformed SQL raises SQLSyntaxError")

    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t15.py <path_to_T15_workspace>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
