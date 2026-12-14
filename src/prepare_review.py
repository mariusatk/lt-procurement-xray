"""Prepare the blind manual-review sheet for the 60 sampled tenders (30 flagged + 30 unflagged controls).

Reads:  docs/anomalies/manual_review_sample.csv              the 60 sampled tenders (ids and numbers only)
        data/processed/anomalies/manual_review_key.csv       which of them was flagged (used ONLY to check the ids match)
        public_money.db: value_anomalies, value_anomaly_groups   the group (CPV division x category x method) and its median
Writes: docs/anomalies/manual_review_sheet.csv    the sheet to fill in: the 60 rows in random order, NO flag column
Does NOT write a key: the answer key stays where evaluate_anomalies.py put it (data/processed/anomalies/manual_review_key.csv,
        not in git). The sheet has no column that tells flagged from control.

Sheet columns: tender_id; year; value_eur; group_median_eur; fold_from_median; my_verdict; my_note
Format: separator ";", decimal comma, encoding utf-8-sig (opens correctly in Excel). my_verdict and my_note are empty.

One limit of the blindness: fold_from_median is shown (as requested), and flagged tenders are by construction far from the
median of their group. A very large or very small fold therefore hints at the answer. Judge the number on its own merits.

Run:    python src/prepare_review.py    (without -I: it imports analysis.py)
"""

import sqlite3

import pandas as pd

from analysis import DB_PATH
from anomalies import PROJECT_DIR

SAMPLE_PATH = PROJECT_DIR / "docs" / "anomalies" / "manual_review_sample.csv"
KEY_PATH = PROJECT_DIR / "data" / "processed" / "anomalies" / "manual_review_key.csv"
SHEET_PATH = PROJECT_DIR / "docs" / "anomalies" / "manual_review_sheet.csv"
SHUFFLE_SEED = 20240607  # fixed, so that running the script again gives the same order
VERDICTS = ["looks plausible", "looks like data error", "unsure"]

SHEET_COLUMNS = ["tender_id", "year", "value_eur", "group_median_eur", "fold_from_median", "my_verdict", "my_note"]


def build_sheet(sample: pd.DataFrame, groups: pd.DataFrame) -> pd.DataFrame:
    """sample: main_ocid, year, contract_value_eur. groups: main_ocid, median_eur. Returns the shuffled sheet."""
    merged = sample.merge(groups, on="main_ocid", how="left", validate="one_to_one")
    if merged["median_eur"].isna().any():
        raise SystemExit("STOP: some sampled tenders have no group median in the database")
    sheet = pd.DataFrame({
        "tender_id": merged["main_ocid"],
        "year": merged["year"],
        "value_eur": merged["contract_value_eur"].round(2),
        "group_median_eur": merged["median_eur"].round(2),
        "fold_from_median": (merged["contract_value_eur"] / merged["median_eur"]).round(2),
        "my_verdict": "",
        "my_note": "",
    })
    return sheet.sample(frac=1, random_state=SHUFFLE_SEED).reset_index(drop=True)[SHEET_COLUMNS]


def main() -> None:
    sample = pd.read_csv(SAMPLE_PATH)
    key = pd.read_csv(KEY_PATH)
    if len(sample) != 60 or set(sample["main_ocid"]) != set(key["main_ocid"]):
        raise SystemExit("STOP: the sample and the answer key do not hold the same 60 tenders")

    connection = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        groups = pd.read_sql_query(
            """SELECT a.main_ocid, g.median_eur
               FROM value_anomalies a
               JOIN value_anomaly_groups g USING (cpv_division, main_category, method_class)""",
            connection,
        )
    finally:
        connection.close()

    sheet = build_sheet(sample, groups)
    sheet.to_csv(SHEET_PATH, index=False, sep=";", decimal=",", encoding="utf-8-sig")
    print(f"Wrote {SHEET_PATH.relative_to(PROJECT_DIR)}: {len(sheet)} rows, columns {list(sheet.columns)}")
    print(f"Fill in 'my_verdict' with exactly one of: {' / '.join(VERDICTS)}")
    print(f"The answer key is NOT in the sheet; it stays in {KEY_PATH.relative_to(PROJECT_DIR)}")


if __name__ == "__main__":
    main()
