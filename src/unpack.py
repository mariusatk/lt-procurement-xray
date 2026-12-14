"""Unpack the raw yearly archives into data/unpacked/<year> and list every file inside.

The archives in data/raw are only read, never changed.
The files inside are NOT opened or analyzed here - only names and sizes are shown.

Run for the years in src/years.py:  python src/unpack.py
Run for chosen years only:         python src/unpack.py 2024
"""

import sys
import tarfile
from pathlib import Path

from years import YEARS

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def unpack(year: int) -> Path | None:
    archive_path = PROJECT_ROOT / "data" / "raw" / f"{year}.csv.tar.gz"
    target_dir = PROJECT_ROOT / "data" / "unpacked" / str(year)
    if not archive_path.exists():
        print(f"[{year}] Archive not found: {archive_path}")
        return None

    if target_dir.exists():
        print(f"[{year}] Folder already exists, not unpacking again: {target_dir}")
    else:
        target_dir.mkdir(parents=True)
        with tarfile.open(archive_path, "r:gz") as archive:
            # filter="data" refuses dangerous paths (e.g. files trying to escape the target folder)
            archive.extractall(target_dir, filter="data")
        print(f"[{year}] Unpacked into: {target_dir}")
    return target_dir


def list_files(year: int, target_dir: Path) -> None:
    files = sorted(path for path in target_dir.rglob("*") if path.is_file())
    print(f"[{year}] Files found: {len(files)}")
    for path in files:
        size_kb = path.stat().st_size / 1024
        print(f"{size_kb:>12,.1f} KB  {path.relative_to(target_dir)}")


if __name__ == "__main__":
    chosen = [int(argument) for argument in sys.argv[1:]] or YEARS
    for chosen_year in chosen:
        folder = unpack(chosen_year)
        if folder is not None:
            list_files(chosen_year, folder)
        print()
