"""Inspect main.csv (2023) without changing anything.

Prints: shape, column names with dtypes, top 15 columns by missing values,
and min/max of columns that look like dates.
Only statistics are printed - no data rows - so no personal data is shown.
"""

from pathlib import Path

import pandas as pd

YEAR = 2023
UNPACKED_DIR = Path(__file__).resolve().parent.parent / "data" / "unpacked" / str(YEAR)


def find_main_csv() -> Path:
    matches = sorted(UNPACKED_DIR.rglob("main.csv"))
    if not matches:
        raise FileNotFoundError(f"main.csv not found under {UNPACKED_DIR}")
    return matches[0]


def main() -> None:
    path = find_main_csv()
    print(f"File: {path}\n")

    # low_memory=False: read the whole file at once so pandas guesses each column type once.
    df = pd.read_csv(path, low_memory=False)

    rows, columns = df.shape
    print(f"Rows: {rows:,}")
    print(f"Columns: {columns:,}\n")

    print("Column names and data types:")
    for name, dtype in df.dtypes.items():
        print(f"  {name}: {dtype}")

    print("\nTop 15 columns by missing values:")
    missing = df.isna().sum().sort_values(ascending=False).head(15)
    for name, count in missing.items():
        print(f"  {name}: {count:,} ({count / rows:.1%})")

    # We do not know the date columns in advance, so we guess by name: any column with "date" in it.
    print("\nDate-like columns (name contains 'date'):")
    date_columns = [name for name in df.columns if "date" in name.lower()]
    if not date_columns:
        print("  none found")
    for name in date_columns:
        # errors="coerce": values that are not valid dates become NaT instead of crashing.
        # utc=True: mixed time zones in one column would otherwise cause an error.
        parsed = pd.to_datetime(df[name], errors="coerce", utc=True)
        not_parsed = df[name].notna().sum() - parsed.notna().sum()
        print(f"  {name}: min={parsed.min()}  max={parsed.max()}  (unparseable: {not_parsed:,})")


if __name__ == "__main__":
    main()
