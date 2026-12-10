"""Cross-platform builder for the clean exam package (`exam_pack.zip`).

Generates a leak-free exam bundle containing ONLY the clean prompts and starter
fixtures (T01..T09), with ZERO verifiers, ground truth, or grading rubrics.

Usage:
    python scripts/build_exam_pack.py
"""

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACK_DIR = ROOT / "exam_pack"
COPY_DIR = PACK_DIR / "copy_into_workspace"
ZIP_PATH = ROOT / "exam_pack.zip"


def main() -> int:
    # Ensure T07 deterministic dirty dataset exists first
    t07_raw = ROOT / "fixtures" / "T07_dirty_data" / "raw_data"
    if not t07_raw.is_dir() or not any(t07_raw.iterdir()):
        print("[INFO] Generating T07 deterministic dirty dataset...")
        rc = subprocess.run([sys.executable, str(ROOT / "scripts" / "generate_t07_data.py")]).returncode
        if rc != 0:
            print("[ERROR] Failed to generate T07 data.")
            return rc

    if PACK_DIR.exists():
        shutil.rmtree(PACK_DIR)
    COPY_DIR.mkdir(parents=True, exist_ok=True)

    # Copy clean continuous exam sheet + opening prompt
    shutil.copy2(ROOT / "prompts" / "START_PROMPT.txt", PACK_DIR / "START_PROMPT.txt")
    shutil.copy2(ROOT / "prompts" / "EXAM_TASKS.md", COPY_DIR / "EXAM_TASKS.md")

    # Create empty starter folders
    for t in ("T01", "T02", "T03", "T04", "T08", "T09"):
        (COPY_DIR / t).mkdir(parents=True, exist_ok=True)

    # Copy populated fixtures for T05, T06, T07
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", ".pytest_cache")
    shutil.copytree(ROOT / "fixtures" / "T05_bugfix_repo", COPY_DIR / "T05", ignore=ignore)
    shutil.copytree(ROOT / "fixtures" / "T06_refactor_legacy", COPY_DIR / "T06", ignore=ignore)
    shutil.copytree(ROOT / "fixtures" / "T07_dirty_data", COPY_DIR / "T07", ignore=ignore)

    # Zip with explicit directory entries so empty T01..T04/T08/T09 extract cleanly
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(PACK_DIR.rglob("*")):
            rel = p.relative_to(PACK_DIR).as_posix()
            if p.is_dir():
                zf.writestr(rel.rstrip("/") + "/", "")
            else:
                zf.write(p, rel)

    print(f"[DONE] Built leak-free exam package: {ZIP_PATH} ({ZIP_PATH.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
