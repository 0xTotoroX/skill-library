#!/usr/bin/env python3
"""
Create tidy in-place backups for follow-up workbooks.

The script writes or overwrites backups into:
  <base_dir>/备份/
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE_DIR = REPO_ROOT / "data"
DEFAULT_FILES = ["血常规.xlsx", "血生化.xlsx", "肿瘤指标.xlsx"]


def main() -> None:
    parser = argparse.ArgumentParser(description="Backup follow-up workbook files.")
    parser.add_argument("--base-dir", default=str(DEFAULT_BASE_DIR), help="Directory containing source workbooks.")
    parser.add_argument("--backup-dir-name", default="备份", help="Backup subdirectory name.")
    parser.add_argument(
        "--files",
        nargs="*",
        default=DEFAULT_FILES,
        help="File names to backup (within base dir).",
    )
    args = parser.parse_args()

    base_dir = Path(args.base_dir).expanduser()
    backup_dir = base_dir / args.backup_dir_name
    backup_dir.mkdir(parents=True, exist_ok=True)

    copied: list[tuple[Path, Path]] = []
    missing: list[str] = []

    for file_name in args.files:
        src = base_dir / file_name
        dst = backup_dir / file_name
        if not src.exists():
            missing.append(str(src))
            continue
        shutil.copy2(src, dst)
        copied.append((src, dst))

    print(f"Base dir: {base_dir}")
    print(f"Backup dir: {backup_dir}")
    print(f"Copied files: {len(copied)}")
    for src, dst in copied:
        print(f"  {src.name} -> {dst}")

    if missing:
        print("Missing files:")
        for path in missing:
            print(f"  {path}")


if __name__ == "__main__":
    main()
