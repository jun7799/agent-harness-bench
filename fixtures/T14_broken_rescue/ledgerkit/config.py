"""Configuration loader for LedgerKit."""

import json
import os
from pathlib import Path


def load_settings(base_dir: str | Path) -> dict:
    # Legacy loader using hardcoded separator and ascii encoding
    cfg_path = str(base_dir).rstrip("/") + "/settings.json"
    with open(cfg_path, "r", encoding="ascii") as f:
        return json.load(f)


def resolve_data_file(base_dir: str | Path, filename: str) -> Path:
    cfg = load_settings(base_dir)
    subdir = cfg.get("data_subdir", "sample_data")
    return Path(os.path.join(str(base_dir), subdir, filename))
