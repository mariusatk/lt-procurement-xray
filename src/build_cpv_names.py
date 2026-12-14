"""Build data/reference/cpv_divisions.csv: the official names of the 2-digit CPV divisions.

Source: the official CPV 2008 classification, file "cpv_2008_ver_2013.xlsx" inside the zip that the
TED website offers on https://ted.europa.eu/en/simap/cpv (link "XLS" under "Current CPV codes"):
    https://ted.europa.eu/documents/d/ted/cpv_2008_xls
The CPV was adopted by Regulation (EC) No 213/2008. Source and licence notes: docs/data_sources.md.

Reads:  data/raw/cpv_2008/cpv_2008_xls.zip   (downloaded here if it is missing; never overwritten)
Writes: data/reference/cpv_divisions.csv     (small, committed to git)

A division is a CPV code of the form NN000000-C (two digits, then six zeros, then a check digit).
The names are copied exactly as the file has them. Nothing is translated or shortened by us.
"""

import io
import urllib.request
import warnings
import zipfile
from pathlib import Path

import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_DIR / "data" / "raw" / "cpv_2008"
ZIP_PATH = RAW_DIR / "cpv_2008_xls.zip"
OUTPUT_PATH = PROJECT_DIR / "data" / "reference" / "cpv_divisions.csv"
DB_PATH = PROJECT_DIR / "data" / "processed" / "public_money.db"

SOURCE_URL = "https://ted.europa.eu/documents/d/ted/cpv_2008_xls"
SHEET_NAME = "CPV codes"


def download_if_missing() -> None:
    """Download the zip once. An existing file is never overwritten (raw data stays untouched)."""
    if ZIP_PATH.exists():
        print(f"Already downloaded: {ZIP_PATH}")
        return
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {SOURCE_URL} ...")
    with urllib.request.urlopen(SOURCE_URL, timeout=60) as response:
        ZIP_PATH.write_bytes(response.read())


def read_cpv_codes() -> pd.DataFrame:
    """Read the sheet "CPV codes" straight out of the zip (nothing is unpacked to disk)."""
    with zipfile.ZipFile(ZIP_PATH) as archive:
        members = [name for name in archive.namelist() if name.lower().endswith(".xlsx")]
        assert len(members) == 1, f"expected exactly one .xlsx in the zip, found {members}"
        workbook_bytes = archive.read(members[0])
    # openpyxl warns about an unknown Excel extension in this file. It does not affect the text cells.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        # dtype=str: codes stay text (leading zeros!). Only an EMPTY cell means "missing".
        return pd.read_excel(io.BytesIO(workbook_bytes), sheet_name=SHEET_NAME, dtype=str,
                             keep_default_na=False, na_values=[""])


def main() -> None:
    download_if_missing()
    codes = read_cpv_codes()
    assert {"CODE", "LT", "EN"} <= set(codes.columns), f"unexpected columns: {list(codes.columns)}"

    # CODE looks like "33000000-0": characters 3-8 are "000000" for a division.
    divisions = codes[codes["CODE"].str[2:8] == "000000"].copy()
    divisions["cpv_division"] = divisions["CODE"].str[:2]
    result = pd.DataFrame({
        "cpv_division": divisions["cpv_division"],
        "cpv_code": divisions["CODE"],
        "name_lt": divisions["LT"].str.strip(),
        "name_en": divisions["EN"].str.strip(),
    }).sort_values("cpv_division").reset_index(drop=True)

    assert not result["cpv_division"].duplicated().any(), "two rows for the same division"
    assert result["cpv_division"].str.len().eq(2).all()
    assert result["name_lt"].notna().all(), "a division has no Lithuanian name in the source"

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(OUTPUT_PATH, index=False, encoding="utf-8")
    print(f"{len(result)} divisions saved to {OUTPUT_PATH}")

    # Optional check against the database: every division used by a tender should have a name.
    if DB_PATH.exists():
        import sqlite3
        connection = sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True)
        used = {row[0] for row in connection.execute("SELECT DISTINCT cpv_division FROM tenders")}
        connection.close()
        missing = sorted(used - set(result["cpv_division"]))
        print(f"Divisions in the database: {len(used)}; without a name in the CPV file: {missing or 'none'}")


if __name__ == "__main__":
    main()
