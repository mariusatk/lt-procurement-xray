"""Inspect several OpenTender CSV tables (2023) without changing anything.

For each table prints: shape, column names with dtypes, top 15 columns by missing values.
Only statistics are printed - no data rows - so no personal data is shown.

Usage: python src/inspect_tables.py awards.csv tender_items.csv bids_statistics.csv
"""

import sys
from pathlib import Path

import pandas as pd

YEAR = 2023
UNPACKED_DIR = Path(__file__).resolve().parent.parent / "data" / "unpacked" / str(YEAR)


def find_csv(filename: str) -> Path:
    matches = sorted(UNPACKED_DIR.rglob(filename))
    if not matches:
        raise FileNotFoundError(f"{filename} not found under {UNPACKED_DIR}")
    return matches[0]


def inspect(filename: str) -> None:
    path = find_csv(filename)
    print("=" * 70)
    print(f"File: {filename}")

    # low_memory=False: read the whole file at once so pandas guesses each column type once.
    df = pd.read_csv(path, low_memory=False)
    rows, columns = df.shape
    print(f"Rows: {rows:,}   Columns: {columns:,}\n")

    print("Column names and data types:")
    for name, dtype in df.dtypes.items():
        print(f"  {name}: {dtype}")

    print("\nTop 15 columns by missing values:")
    missing = df.isna().sum().sort_values(ascending=False).head(15)
    for name, count in missing.items():
        print(f"  {name}: {count:,} ({count / rows:.1%})")
    print()


def main() -> None:
    filenames = sys.argv[1:]
    if not filenames:
        print("Give at least one file name, e.g. awards.csv")
        return
    for filename in filenames:
        inspect(filename)


if __name__ == "__main__":
    main()
