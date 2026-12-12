"""Cross-platform builder for clean, leak-free exam packages (`exam_pack.zip` / `exam_pack_v2.zip`).

Generates exam bundles containing ONLY clean prompts and starter fixtures,
with ZERO verifiers, ground truth, or grading rubrics.

Usage:
    python scripts/build_exam_pack.py --suite v1    # Suite V1 (T01 ~ T10) -> exam_pack.zip
    python scripts/build_exam_pack.py --suite v2    # Suite V2 (T11 ~ T20) -> exam_pack_v2.zip
    python scripts/build_exam_pack.py --suite all   # Build both suites (default)
"""

import argparse
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache")


def zip_directory(src_dir: Path, zip_path: Path) -> None:
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(src_dir.rglob("*")):
            rel = p.relative_to(src_dir).as_posix()
            if p.is_dir():
                zf.writestr(rel.rstrip("/") + "/", "")
            else:
                zf.write(p, rel)
    print(f"[DONE] Built leak-free exam package: {zip_path} ({zip_path.stat().st_size:,} bytes)")


def build_v1() -> int:
    t07_raw = ROOT / "fixtures" / "T07_dirty_data" / "raw_data"
    if not t07_raw.is_dir() or not any(t07_raw.iterdir()):
        print("[INFO] Generating T07 deterministic dirty dataset...")
        rc = subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_t07_data.py")]).returncode
        if rc != 0:
            print("[ERROR] Failed to generate T07 data.")
            return rc

    pack_dir = ROOT / "exam_pack"
    copy_dir = pack_dir / "copy_into_workspace"
    if pack_dir.exists():
        shutil.rmtree(pack_dir)
    copy_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(ROOT / "prompts" / "START_PROMPT.txt", pack_dir / "START_PROMPT.txt")
    shutil.copy2(ROOT / "prompts" / "EXAM_TASKS.md", copy_dir / "EXAM_TASKS.md")

    for t in ("T01", "T02", "T03", "T04", "T08", "T09"):
        (copy_dir / t).mkdir(parents=True, exist_ok=True)

    shutil.copytree(ROOT / "fixtures" / "T05_bugfix_repo", copy_dir / "T05", ignore=IGNORE)
    shutil.copytree(ROOT / "fixtures" / "T06_refactor_legacy", copy_dir / "T06", ignore=IGNORE)
    shutil.copytree(ROOT / "fixtures" / "T07_dirty_data", copy_dir / "T07", ignore=IGNORE)

    zip_directory(pack_dir, ROOT / "exam_pack.zip")
    return 0


def build_v2() -> int:
    pack_dir = ROOT / "exam_pack_v2"
    copy_dir = pack_dir / "copy_into_workspace"
    if pack_dir.exists():
        shutil.rmtree(pack_dir)
    copy_dir.mkdir(parents=True, exist_ok=True)

    shutil.copy2(ROOT / "prompts" / "v2" / "START_PROMPT.txt", pack_dir / "START_PROMPT.txt")
    shutil.copy2(ROOT / "prompts" / "v2" / "EXAM_TASKS.md", copy_dir / "EXAM_TASKS.md")

    for t in ("T11", "T12", "T15", "T17", "T18", "T19"):
        (copy_dir / t).mkdir(parents=True, exist_ok=True)

    shutil.copytree(ROOT / "fixtures" / "T13_security_audit", copy_dir / "T13", ignore=IGNORE)
    shutil.copytree(ROOT / "fixtures" / "T14_broken_rescue", copy_dir / "T14", ignore=IGNORE)
    shutil.copytree(ROOT / "fixtures" / "T16_large_repo", copy_dir / "T16", ignore=IGNORE)

    zip_directory(pack_dir, ROOT / "exam_pack_v2.zip")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Build leak-free exam packs for V1 and/or V2")
    parser.add_argument("--suite", choices=["v1", "v2", "all"], default="all")
    args = parser.parse_args()

    if args.suite in ("v1", "all"):
        rc = build_v1()
        if rc != 0:
            return rc
    if args.suite in ("v2", "all"):
        rc = build_v2()
        if rc != 0:
            return rc
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
