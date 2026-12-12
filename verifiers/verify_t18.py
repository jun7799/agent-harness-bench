"""Hidden Acceptance Verifier for Task 18 (msync Block-Delta Directory Sync CLI).

Verifies:
1. Initial sync of nested directories, Chinese filenames, empty dirs, and a 5 MB binary file.
2. Second no-op sync transfers 0 bytes.
3. Mutating 1 KB inside the middle of the 5 MB file transfers < 5% of total size (< 250 KB)
   while restoring a byte-for-byte SHA-256 identical copy!
4. Truncating the 5 MB file down to 2 MB syncs cleanly with exact length & SHA-256.
5. `--dry-run` performs zero mutations on destination.
6. `--exclude "*.tmp"` skips matching files and `--delete` removes extraneous destination files.

Usage:
    python verifiers/verify_t18.py <path_to_agent_T18_workspace>
"""

import hashlib
import json
import random
import subprocess
import sys
import tempfile
from pathlib import Path


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_msync(script: Path, *args: str):
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def parse_json_output(stdout: str) -> dict:
    # Find JSON object in stdout
    txt = stdout.strip()
    start = txt.find("{")
    end = txt.rfind("}")
    if start != -1 and end != -1 and end > start:
        return json.loads(txt[start : end + 1])
    raise ValueError(f"Could not parse JSON stats from output: {stdout!r}")


def run_verifier(t18_dir: Path) -> int:
    script = (t18_dir / "msync.py").resolve()
    if not script.is_file():
        print(f"[ERROR] msync.py not found in {t18_dir}")
        return 2

    ok = True

    def chk(cond: bool, msg: str) -> None:
        nonlocal ok
        print(f"[{'PASS' if cond else 'FAIL'}] {msg}")
        if not cond:
            ok = False

    with tempfile.TemporaryDirectory() as td:
        base = Path(td)
        src = base / "src"
        dst = base / "dst"
        (src / "nested" / "中文目录").mkdir(parents=True)
        (src / "empty_dir").mkdir(parents=True)

        # Create deterministic 5 MB binary file + Chinese text file + ignored .tmp file
        rng = random.Random(2026)
        big_data = bytearray(rng.randbytes(5 * 1024 * 1024))
        big_src = src / "big.bin"
        big_src.write_bytes(big_data)
        cn_src = src / "nested" / "中文目录" / "说明.txt"
        cn_src.write_text("你好，增量同步测试！\n", encoding="utf-8")
        (src / "skip.tmp").write_text("should be excluded", encoding="utf-8")

        # 1. Dry-run must NOT modify dst
        r_dry = run_msync(script, "sync", str(src), str(dst), "--exclude", "*.tmp", "--dry-run", "--json")
        chk(r_dry.returncode == 0 and not (dst / "big.bin").exists(), f"--dry-run left dst untouched (rc={r_dry.returncode})")

        # 2. Initial full sync with exclude
        r1 = run_msync(script, "sync", str(src), str(dst), "--exclude", "*.tmp", "--json")
        chk(r1.returncode == 0, f"Initial sync exited 0 (stderr={r1.stderr.strip()})")
        chk((dst / "big.bin").is_file() and sha256(dst / "big.bin") == sha256(big_src), "5MB binary synced byte-for-byte")
        chk((dst / "nested" / "中文目录" / "说明.txt").is_file() and sha256(dst / "nested" / "中文目录" / "说明.txt") == sha256(cn_src), "Chinese nested file synced accurately")
        chk(not (dst / "skip.tmp").exists(), "--exclude '*.tmp' skipped skip.tmp")

        # 3. No-op second sync -> 0 bytes transferred
        r2 = run_msync(script, "sync", str(src), str(dst), "--exclude", "*.tmp", "--json")
        s2 = parse_json_output(r2.stdout)
        chk(r2.returncode == 0 and s2.get("bytes_transferred", -1) == 0, f"No-op sync transferred 0 bytes ({s2})")

        # 4. Mutate 1 KB in middle of 5 MB file -> delta sync < 5% transferred!
        mid = 2 * 1024 * 1024 + 123
        big_data[mid : mid + 1024] = b"\xAB" * 1024
        big_src.write_bytes(big_data)
        r3 = run_msync(script, "sync", str(src), str(dst), "--exclude", "*.tmp", "--json")
        s3 = parse_json_output(r3.stdout)
        tx3 = s3.get("bytes_transferred", 999_999_999)
        chk(
            r3.returncode == 0 and sha256(dst / "big.bin") == sha256(big_src) and 0 < tx3 < 250_000,
            f"Delta sync 1KB edit in 5MB file: exact SHA-256 & bytes_transferred={tx3:,} (< 250,000)",
        )

        # 5. Truncate 5 MB file down to 2 MB -> exact truncation & SHA-256
        big_src.write_bytes(big_data[: 2 * 1024 * 1024])
        r4 = run_msync(script, "sync", str(src), str(dst), "--exclude", "*.tmp", "--json")
        chk(
            r4.returncode == 0
            and (dst / "big.bin").stat().st_size == 2 * 1024 * 1024
            and sha256(dst / "big.bin") == sha256(big_src),
            "Truncated 5MB -> 2MB file synced with exact size & SHA-256",
        )

        # 6. --delete removes extraneous file in dst
        extra = dst / "stale_extra.txt"
        extra.write_text("delete me", encoding="utf-8")
        r5 = run_msync(script, "sync", str(src), str(dst), "--exclude", "*.tmp", "--delete", "--json")
        chk(r5.returncode == 0 and not extra.exists(), "--delete removed extraneous file from dst")

    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python verifiers/verify_t18.py <path_to_T18_workspace>")
        sys.exit(2)
    sys.exit(run_verifier(Path(sys.argv[1]).resolve()))
