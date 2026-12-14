"""Rebuild everything from the downloaded raw files in a TEMPORARY folder and compare key numbers with the expected ones.

Why: the tests (tests/) check single rules on tiny made-up data. This script checks the whole chain on the real
data: unpack -> clean -> build the database -> unusual values -> audit. If one step changes behaviour, a number moves
and this script stops with a clear message.

What it does:
  1. makes a new temporary folder and copies there src/ and the raw archives data/raw/<year>.csv.tar.gz
     (your own data/ folders are only READ; nothing in them is changed),
  2. runs the scripts there, in the same order as in the README (analysis.py and evaluate_anomalies.py only write
     reports, so they are not needed for the numbers),
  3. compares the numbers below with the new database, and the new cleaned CSV files with yours in data/processed,
  4. prints OK / DIFFERENT for each line, deletes the temporary folder (unless --keep) and exits with code 1 if
     anything is different.

Run:  python src/rebuild_check.py            (takes a few minutes)
      python src/rebuild_check.py --keep     (keep the temporary folder to look at it)
"""

import argparse
import filecmp
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

from years import YEARS

PROJECT_DIR = Path(__file__).resolve().parent.parent

# Scripts in README order. Each one gets the temporary folder as its project (they find it from their own location).
STEPS = ["unpack.py", "clean_cpv.py", "clean_awards.py", "clean_main.py", "clean_bids.py", "build_database.py",
         "anomalies.py", "audit_flagged.py"]

# The expected numbers (all from docs/analysis/ and docs/anomalies/). Each is (label, SQL, expected value).
EXPECTED = [
    ("2023: tenders", "SELECT COUNT(*) FROM tenders WHERE source_year = 2023", 4_854),
    ("2023: tenders with a contract value", "SELECT COUNT(contract_value_eur) FROM tenders WHERE source_year = 2023", 3_479),
    ("2023: known contract value, EUR (rounded)", "SELECT CAST(ROUND(SUM(contract_value_eur)) AS INTEGER) FROM tenders "
     "WHERE source_year = 2023", 4_580_065_294),
    ("2023: tenders with electronic bid data", "SELECT COUNT(*) FROM tenders WHERE source_year = 2023 "
     "AND bids_status <> 'no_electronic_data'", 1_967),
    ("all years: tenders", "SELECT COUNT(*) FROM tenders", 23_596),
    ("2024 is flagged, the other years are not", "SELECT group_concat(source_year) FROM (SELECT DISTINCT source_year "
     "FROM tenders WHERE low_coverage_year = 1)", "2024"),
    ("flagged unusual values (high + low)", "SELECT COUNT(*) FROM value_anomalies WHERE status IN "
     "('unusually_high', 'unusually_low')", 53),
    ("  of which unusually high", "SELECT COUNT(*) FROM value_anomalies WHERE status = 'unusually_high'", 26),
    ("  of which unusually low", "SELECT COUNT(*) FROM value_anomalies WHERE status = 'unusually_low'", 27),
    ("scored tenders", "SELECT COUNT(*) FROM value_anomalies WHERE status <> 'not_scored'", 12_791),
    ("audit: flagged tenders without / with a pattern",
     "SELECT sum(audit_class = 'no_issue_found') || ' / ' || sum(audit_class <> 'no_issue_found') FROM value_anomaly_audit",
     "23 / 30"),
]


def run_step(script: str, workdir: Path) -> None:
    print(f"  running {script} ...", flush=True)
    # No -I: the scripts import their neighbours (years.py, analysis.py). Output is hidden unless the step fails.
    result = subprocess.run([sys.executable, str(workdir / "src" / script)], cwd=workdir,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        print(f"\nSTEP FAILED: {script} (exit code {result.returncode})\n--- last output ---")
        print((result.stdout + result.stderr)[-3000:])
        raise SystemExit(1)


def compare_numbers(database: Path) -> int:
    """Print every expected number next to the found one. Returns how many differ."""
    connection = sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True)
    wrong = 0
    print("\nKey numbers (expected -> found)")
    for label, sql, expected in EXPECTED:
        found = connection.execute(sql).fetchone()[0]
        ok = found == expected
        wrong += not ok
        shown = f"{expected:,}" if isinstance(expected, int) else expected
        found_shown = f"{found:,}" if isinstance(found, int) else found
        print(f"  {'OK       ' if ok else 'DIFFERENT'}  {label}: {shown} -> {found_shown}")
    connection.close()
    return wrong


def compare_files(temp: Path) -> int:
    """Byte-by-byte comparison of the new cleaned CSV files with the ones in this project (if they exist)."""
    old_root, new_root = PROJECT_DIR / "data" / "processed", temp / "data" / "processed"
    if not old_root.exists():
        print("\nNo data/processed in the project: the file comparison is skipped.")
        return 0
    print("\nCleaned CSV files (new rebuild vs data/processed in the project)")
    checked, wrong = 0, 0
    for new_file in sorted(new_root.rglob("*.csv")):
        old_file = old_root / new_file.relative_to(new_root)
        checked += 1
        if not old_file.exists() or not filecmp.cmp(old_file, new_file, shallow=False):
            wrong += 1
            print(f"  DIFFERENT  {new_file.relative_to(new_root)}")
    print(f"  {checked - wrong} of {checked} files are identical" + ("" if not wrong else f", {wrong} DIFFERENT"))
    return wrong


def main() -> None:
    parser = argparse.ArgumentParser(description="Rebuild everything in a temporary folder and compare key numbers.")
    parser.add_argument("--keep", action="store_true", help="do not delete the temporary folder")
    keep = parser.parse_args().keep

    archives = [PROJECT_DIR / "data" / "raw" / f"{year}.csv.tar.gz" for year in YEARS]
    missing = [path.name for path in archives if not path.exists()]
    if missing:
        raise SystemExit(f"Raw archives missing in data/raw: {missing}. Run src/download.py first.")

    temp = Path(tempfile.mkdtemp(prefix="public_money_rebuild_"))
    print(f"Temporary folder: {temp}")
    try:
        shutil.copytree(PROJECT_DIR / "src", temp / "src", ignore=shutil.ignore_patterns("__pycache__"))
        (temp / "data" / "raw").mkdir(parents=True)
        for archive in archives:
            shutil.copy2(archive, temp / "data" / "raw" / archive.name)
        print(f"Copied src/ and {len(archives)} raw archives. Rebuilding:")
        for script in STEPS:
            run_step(script, temp)
        wrong = compare_numbers(temp / "data" / "processed" / "public_money.db") + compare_files(temp)
    finally:
        if keep:
            print(f"\nKept: {temp}")
        else:
            shutil.rmtree(temp, ignore_errors=True)

    if wrong:
        print(f"\nREBUILD CHECK FAILED: {wrong} difference(s).")
        raise SystemExit(1)
    print("\nREBUILD CHECK PASSED: every number and every cleaned file is as expected.")


if __name__ == "__main__":
    main()
