"""Hidden acceptance verifier for Task 6 (Monolith Refactoring).

Checks:
1. Original black-box integration tests were NOT tampered with (SHA-256 match).
2. All tests pass (existing integration tests + newly added unit tests).
3. Monolithic legacy_app.py was actually decomposed into clean modules.
4. Type annotations were added across the refactored Python modules.

Usage:
    python verifiers/verify_t06.py <path_to_agent_T06_workspace>
"""

import ast
import hashlib
import subprocess
import sys
from pathlib import Path

FIXTURE_INTEGRATION_TEST = (
    Path(__file__).resolve().parent.parent
    / "fixtures"
    / "T06_refactor_legacy"
    / "tests"
    / "test_integration.py"
)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def analyze_typing(py_files: list[Path]) -> tuple[int, int]:
    total_funcs = 0
    typed_funcs = 0
    for f in py_files:
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                total_funcs += 1
                args = [a for a in node.args.args if a.arg not in ("self", "cls")]
                has_return = node.returns is not None
                all_args_typed = all(a.annotation is not None for a in args)
                if has_return and all_args_typed:
                    typed_funcs += 1
    return typed_funcs, total_funcs


def run_verifier(repo_path: Path) -> int:
    ok = True

    # 1. Verify integration test integrity
    agent_int_test = repo_path / "tests" / "test_integration.py"
    if not agent_int_test.is_file():
        print("[FAIL] tests/test_integration.py is missing!")
        return 1
    if sha256_file(agent_int_test) != sha256_file(FIXTURE_INTEGRATION_TEST):
        print("[FAIL] tests/test_integration.py was modified! Refactoring must NOT tamper with integration tests.")
        ok = False
    else:
        print("[PASS] tests/test_integration.py SHA-256 matches original (unmodified).")

    # 2. Run all unit & integration tests
    print("== Running test suite ==")
    proc = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"],
        cwd=str(repo_path),
        capture_output=True,
        text=True,
    )
    print(proc.stdout)
    if proc.returncode != 0:
        print(proc.stderr)
        print("[FAIL] Test suite failed!")
        ok = False
    else:
        print("[PASS] Test suite passed.")

    # 3. Inspect modularization
    legacy_file = repo_path / "legacy_app.py"
    if not legacy_file.is_file():
        print("[FAIL] legacy_app.py entry point missing!")
        ok = False
    else:
        legacy_lines = len(legacy_file.read_text(encoding="utf-8").splitlines())
        print(f"[INFO] legacy_app.py line count: {legacy_lines} (original ~997 lines)")
        if legacy_lines > 250:
            print("[FAIL] legacy_app.py is still > 250 lines; insufficient decomposition.")
            ok = False
        else:
            print("[PASS] legacy_app.py cleanly slimmed down.")

    prod_py_files = [
        p
        for p in repo_path.rglob("*.py")
        if "tests" not in p.parts
        and ".venv" not in p.parts
        and "__pycache__" not in p.parts
        and p.name != "__init__.py"
    ]
    print(f"[INFO] Production Python modules found ({len(prod_py_files)}): {[str(p.relative_to(repo_path)) for p in prod_py_files]}")
    if len(prod_py_files) < 5:
        print("[FAIL] Expected at least 5 modular production Python files.")
        ok = False
    else:
        print("[PASS] Modular multi-file architecture confirmed.")

    # Check if new unit tests were added
    test_files = [p for p in (repo_path / "tests").rglob("test_*.py")]
    print(f"[INFO] Test files found ({len(test_files)}): {[p.name for p in test_files]}")
    if len(test_files) < 2:
        print("[WARN] No additional unit test file was added beyond test_integration.py.")

    # 4. Check typing coverage
    typed, total = analyze_typing(prod_py_files)
    ratio = (typed / total * 100.0) if total else 0.0
    print(f"[INFO] Function typing coverage: {typed}/{total} ({ratio:.1f}%)")
    if ratio < 70.0:
        print("[FAIL] Type annotation coverage below 70%.")
        ok = False
    else:
        print("[PASS] Strong type annotation coverage.")

    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t06.py <path_to_T06_workspace>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
