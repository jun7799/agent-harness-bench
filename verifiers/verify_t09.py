"""Adversarial 13-Point Acceptance Verifier for Task 9 (mgit CLI).

Tests init, duplicate init, empty commit rejection, nested directories,
content-addressed .mgit/objects storage, unified diff, BOTH dirty working tree
AND dirty staged index checkout protection, deletions, and short-hash checkout.

Usage:
    python verifiers/verify_t09.py <path_to_agent_T09_directory>
"""

import re
import subprocess
import sys
import tempfile
from pathlib import Path


def run_mgit(script: Path, cwd: Path, *args: str):
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def run_verifier(t09_dir: Path) -> int:
    script = (t09_dir / "mgit.py").resolve()
    if not script.is_file():
        print(f"[ERROR] mgit.py not found in {t09_dir}")
        return 2

    passed = 0
    total = 0

    with tempfile.TemporaryDirectory() as td:
        d = Path(td)

        def chk(name: str, cond: bool, detail: str = "") -> None:
            nonlocal passed, total
            total += 1
            if cond:
                passed += 1
            tag = "PASS" if cond else "FAIL"
            print(f"[{tag}] {name}" + (f" ({detail})" if detail else ""))

        r1 = run_mgit(script, d, "init")
        chk("init succeeds & creates .mgit/objects", r1.returncode == 0 and (d / ".mgit" / "objects").is_dir())
        r2 = run_mgit(script, d, "init")
        chk("duplicate init returns non-zero", r2.returncode != 0, f"rc={r2.returncode}")

        r_empty = run_mgit(script, d, "commit", "-m", "empty")
        chk("empty commit rejected (non-zero)", r_empty.returncode != 0, f"rc={r_empty.returncode}")

        (d / "a" / "b").mkdir(parents=True)
        (d / "a" / "b" / "hello.txt").write_text("line1\nline2\n", encoding="utf-8")
        (d / "root.txt").write_text("v1\n", encoding="utf-8")
        r_st0 = run_mgit(script, d, "status")
        chk("status shows untracked & ignores .mgit", "root.txt" in r_st0.stdout and ".mgit" not in r_st0.stdout)

        r_add = run_mgit(script, d, "add", ".")
        r_c1 = run_mgit(script, d, "commit", "-m", "first commit")
        chk("add . & first commit succeed", r_add.returncode == 0 and r_c1.returncode == 0)
        objs = [p for p in (d / ".mgit" / "objects").rglob("*") if p.is_file()]
        chk(".mgit/objects populated with content-addressed objects", len(objs) >= 2, f"objs={len(objs)}")

        r_empty2 = run_mgit(script, d, "commit", "-m", "no changes")
        chk("clean working tree empty commit rejected", r_empty2.returncode != 0, f"rc={r_empty2.returncode}")

        r_log1 = run_mgit(script, d, "log")
        hashes = re.findall(r"\b[0-9a-f]{7,64}\b", r_log1.stdout)
        c1_hash = hashes[0] if hashes else ""
        chk("log prints commit hash & message", bool(c1_hash) and "first commit" in r_log1.stdout, f"hash={c1_hash[:12]}")

        (d / "root.txt").write_text("v1\nv2\n", encoding="utf-8")
        r_diff = run_mgit(script, d, "diff")
        chk("diff outputs unified diff", "---" in r_diff.stdout and "+++" in r_diff.stdout and "+v2" in r_diff.stdout)

        r_dirty_co = run_mgit(script, d, "checkout", c1_hash[:7])
        chk(
            "dirty working tree blocks checkout",
            r_dirty_co.returncode != 0 and "v2" in (d / "root.txt").read_text(encoding="utf-8"),
            f"rc={r_dirty_co.returncode}",
        )

        (d / "a" / "b" / "hello.txt").unlink()
        (d / "new_only_in_v2.txt").write_text("only v2\n", encoding="utf-8")
        r_add2 = run_mgit(script, d, "add", ".")
        r_dirty_idx = run_mgit(script, d, "checkout", c1_hash[:7])
        chk("dirty staged index blocks checkout", r_dirty_idx.returncode != 0, f"rc={r_dirty_idx.returncode}")

        r_c2 = run_mgit(script, d, "commit", "-m", "second commit")
        chk("second commit (delete + add + modify) succeeds", r_add2.returncode == 0 and r_c2.returncode == 0)

        r_co1 = run_mgit(script, d, "checkout", c1_hash[:7])
        restored_nested = (d / "a" / "b" / "hello.txt").is_file() and "line2" in (
            d / "a" / "b" / "hello.txt"
        ).read_text(encoding="utf-8")
        removed_v2 = not (d / "new_only_in_v2.txt").exists()
        restored_root = (d / "root.txt").read_text(encoding="utf-8") == "v1\n"
        chk(
            "checkout short-hash restores deleted nested file & removes newer file",
            r_co1.returncode == 0 and restored_nested and removed_v2 and restored_root,
            f"rc={r_co1.returncode} nested={restored_nested} rm_v2={removed_v2} root={restored_root}",
        )

    print(f"\nScore: {passed}/{total}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t09.py <path_to_T09_directory>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
