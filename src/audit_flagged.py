"""Data-quality audit of the flagged (unusually high / unusually low) contract values, against the RAW csv files.

Question: for each flagged tender, does the raw data show a pattern that is consistent with a data problem
(and so with a "unusual value" that is not an unusual purchase)? This does not say what is true. It only sorts
the flagged tenders into groups by what their raw rows look like.

Reads:  data/processed/public_money.db     (read-only: which tenders are flagged, their value and year)
        data/unpacked/<year>/awards.csv        main_ocid, relatedLots, value_amount, value_currency
        data/unpacked/<year>/tender_lots.csv   main_ocid, value_amount, value_currency (the estimate of each lot)
        data/unpacked/<year>/main.csv          ocid, tender_value_amount, tender_value_currency (the tender estimate)
        Only ids, amounts, currencies and lot ids are read - no titles, no buyer or supplier names.
Writes: docs/anomalies/flagged_audit.csv             one row per flagged tender (ids and numbers only)
        docs/anomalies/data_quality_audit.md         counts per class and direction (generated)
        public_money.db: table value_anomaly_audit   the same rows, so that the app can show the class (the app reads
        only the database). Needs the table value_anomalies, so run src/anomalies.py first.

The classes (the FIRST one that applies is used; the single signs are also counted on their own):
  1. currency_or_field_issue    an award row in another currency than EUR, or without an amount, or the tender's
                                value in the database does not equal what the raw award rows give
  2. multi_award_different      a lot with several awards whose values are NOT equal (our rule takes the largest)
  3. repeated_or_summed_lots    (a) several awards of one lot with the SAME value (one value repeated for every
                                supplier, we count it once), or (b) the same value in several lots, or the value is
                                (within 1%) a whole multiple of the estimated value with as many lots awarded
                                (a pattern consistent with a total that was repeated for each lot and then added up)
  4. units_candidate            a value below 1,000 EUR that no estimated value confirms, or a value 100 or more
                                times larger / smaller than the estimated value (a pattern consistent with a value
                                entered in other units, for example thousands)
  5. no_issue_found             none of the above

Run:    python src/audit_flagged.py    (without -I: it imports anomalies.py and years.py)
"""

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

from analysis import DB_PATH, to_markdown_table
from anomalies import PROJECT_DIR, STATUS_HIGH, STATUS_LOW
from years import unpacked_dir

DOCS_DIR = PROJECT_DIR / "docs" / "anomalies"
CLASSES = ["currency_or_field_issue", "multi_award_different", "repeated_or_summed_lots", "units_candidate",
           "no_issue_found"]
SMALL_VALUE_EUR = 1000          # a flagged-low value under this and not confirmed by an estimate = units candidate
FAR_FROM_ESTIMATE = 100         # value / estimate at least this (or at most 1 / this) = units candidate
CONFIRMS = (0.5, 2.0)           # an estimate within half to double of the value "confirms" the value


def read_raw(year: int, filename: str, columns: list, ids: set, id_column: str) -> pd.DataFrame:
    """Read some columns of a raw table as text/number and keep only the rows of the given tenders."""
    path = sorted(unpacked_dir(year).rglob(filename))[0]
    table = pd.read_csv(path, usecols=columns, dtype=str)
    return table[table[id_column].isin(ids)]


def load_flagged() -> pd.DataFrame:
    """The flagged tenders (from the database), with their value and the estimated value of the database."""
    connection = sqlite3.connect(DB_PATH.as_uri() + "?mode=ro", uri=True)
    try:
        sql = """
            SELECT a.main_ocid, a.source_year, a.status, a.cpv_division, a.main_category, a.method_class,
                   a.fold_vs_group_median, a.group_n, t.contract_value_eur, t.n_lots
            FROM value_anomalies AS a JOIN tenders AS t ON t.main_ocid = a.main_ocid
            WHERE a.status IN (?, ?)
        """
        return pd.read_sql_query(sql, connection, params=(STATUS_HIGH, STATUS_LOW))
    finally:
        connection.close()


def audit_year(year: int, flagged: pd.DataFrame) -> list:
    """Look at the raw rows of every flagged tender of one year. Returns one dictionary per tender."""
    ids = set(flagged["main_ocid"])
    awards = read_raw(year, "awards.csv", ["main_ocid", "relatedLots", "value_amount", "value_currency"], ids, "main_ocid")
    awards["value_amount"] = pd.to_numeric(awards["value_amount"])
    lots = read_raw(year, "tender_lots.csv", ["main_ocid", "value_amount", "value_currency"], ids, "main_ocid")
    lots["value_amount"] = pd.to_numeric(lots["value_amount"])
    main = read_raw(year, "main.csv", ["ocid", "tender_value_amount", "tender_value_currency"], ids, "ocid")
    main["tender_value_amount"] = pd.to_numeric(main["tender_value_amount"])
    main = main.set_index("ocid")

    rows = []
    for tender in flagged.itertuples():
        a = awards[awards["main_ocid"] == tender.main_ocid]
        l = lots[lots["main_ocid"] == tender.main_ocid]
        eur = a[(a["value_currency"] == "EUR") & a["value_amount"].notna()]

        # --- what the award rows say (the same rule as in clean_awards.py: largest per lot, then the sum)
        per_lot = eur.groupby("relatedLots")["value_amount"].agg(["max", "size", "nunique"])
        raw_value = float(per_lot["max"].sum())
        n_award_lots = int(a["relatedLots"].nunique())
        other_currency = int((a["value_currency"].notna() & (a["value_currency"] != "EUR")).sum())
        missing_amount = int(a["value_amount"].isna().sum())

        # --- the estimate: the tender's own estimate in EUR, otherwise the sum of the lot estimates in EUR
        est = np.nan
        if tender.main_ocid in main.index:
            row = main.loc[tender.main_ocid]
            if row["tender_value_currency"] == "EUR" and row["tender_value_amount"] > 0:
                est = float(row["tender_value_amount"])
        if np.isnan(est) and len(l) and (l["value_currency"] == "EUR").all() and l["value_amount"].notna().all():
            est = float(l["value_amount"].sum()) or np.nan
        value = float(tender.contract_value_eur)
        ratio = value / est if est == est else np.nan

        # --- the single signs
        sign = {
            "other_currency_or_missing_amount": other_currency > 0 or missing_amount > 0,
            "database_value_differs_from_raw": abs(raw_value - value) > 0.01,
            "multi_award_different": int(((per_lot["size"] > 1) & (per_lot["nunique"] > 1)).sum()) > 0,
            "same_value_repeated_in_lot": int(((per_lot["size"] > 1) & (per_lot["nunique"] == 1)).sum()) > 0,
            "same_value_in_several_lots": len(per_lot) >= 2 and per_lot["max"].nunique() == 1,
        }
        multiple = round(ratio) if ratio == ratio else 0
        sign["whole_multiple_of_estimate"] = bool(
            ratio == ratio and n_award_lots >= 2 and 2 <= multiple <= n_award_lots and abs(ratio - multiple) / multiple <= 0.01)
        confirmed = ratio == ratio and CONFIRMS[0] <= ratio <= CONFIRMS[1]
        sign["small_value_not_confirmed"] = value < SMALL_VALUE_EUR and not confirmed
        sign["far_from_estimate"] = bool(ratio == ratio and (ratio >= FAR_FROM_ESTIMATE or ratio <= 1 / FAR_FROM_ESTIMATE))
        # Not part of the classes: the value covers only the lots that have an award row.
        only_some_lots = bool(tender.n_lots and n_award_lots < tender.n_lots)

        if sign["other_currency_or_missing_amount"] or sign["database_value_differs_from_raw"]:
            cls = "currency_or_field_issue"
        elif sign["multi_award_different"]:
            cls = "multi_award_different"
        elif sign["same_value_repeated_in_lot"] or sign["same_value_in_several_lots"] or sign["whole_multiple_of_estimate"]:
            cls = "repeated_or_summed_lots"
        elif sign["small_value_not_confirmed"] or sign["far_from_estimate"]:
            cls = "units_candidate"
        else:
            cls = "no_issue_found"
        rows.append({
            "main_ocid": tender.main_ocid, "year": year,
            "direction": "high" if tender.status == STATUS_HIGH else "low",
            "contract_value_eur": round(value, 2), "estimate_eur": round(est, 2) if est == est else np.nan,
            "value_over_estimate": round(ratio, 4) if ratio == ratio else np.nan,
            "fold_vs_group_median": tender.fold_vs_group_median, "group_n": tender.group_n,
            "n_lots": tender.n_lots, "n_lots_with_award": n_award_lots, "n_award_rows": len(a),
            **{name: bool(flag) for name, flag in sign.items()}, "awards_cover_only_some_lots": only_some_lots,
            "class": cls,
        })
    return rows


AUDIT_TABLE_SQL = """
    CREATE TABLE value_anomaly_audit (
        main_ocid                          TEXT PRIMARY KEY REFERENCES value_anomalies (main_ocid),
        audit_class                        TEXT NOT NULL CHECK (audit_class IN
            ('currency_or_field_issue', 'multi_award_different', 'repeated_or_summed_lots', 'units_candidate',
             'no_issue_found')),
        estimate_eur                       REAL,
        value_over_estimate                REAL,
        n_lots_with_award                  INTEGER NOT NULL,
        n_award_rows                       INTEGER NOT NULL,
        other_currency_or_missing_amount   INTEGER NOT NULL CHECK (other_currency_or_missing_amount IN (0, 1)),
        database_value_differs_from_raw    INTEGER NOT NULL CHECK (database_value_differs_from_raw IN (0, 1)),
        multi_award_different              INTEGER NOT NULL CHECK (multi_award_different IN (0, 1)),
        same_value_repeated_in_lot         INTEGER NOT NULL CHECK (same_value_repeated_in_lot IN (0, 1)),
        same_value_in_several_lots         INTEGER NOT NULL CHECK (same_value_in_several_lots IN (0, 1)),
        whole_multiple_of_estimate         INTEGER NOT NULL CHECK (whole_multiple_of_estimate IN (0, 1)),
        small_value_not_confirmed          INTEGER NOT NULL CHECK (small_value_not_confirmed IN (0, 1)),
        far_from_estimate                  INTEGER NOT NULL CHECK (far_from_estimate IN (0, 1)),
        awards_cover_only_some_lots        INTEGER NOT NULL CHECK (awards_cover_only_some_lots IN (0, 1)),
        -- the class must be the one that the signs give (the same order as in the rules above)
        CHECK (audit_class = CASE
            WHEN other_currency_or_missing_amount OR database_value_differs_from_raw THEN 'currency_or_field_issue'
            WHEN multi_award_different THEN 'multi_award_different'
            WHEN same_value_repeated_in_lot OR same_value_in_several_lots OR whole_multiple_of_estimate
                THEN 'repeated_or_summed_lots'
            WHEN small_value_not_confirmed OR far_from_estimate THEN 'units_candidate'
            ELSE 'no_issue_found' END)
    );
"""
AUDIT_COLUMNS = ["main_ocid", "class", "estimate_eur", "value_over_estimate", "n_lots_with_award", "n_award_rows",
                 "other_currency_or_missing_amount", "database_value_differs_from_raw", "multi_award_different",
                 "same_value_repeated_in_lot", "same_value_in_several_lots", "whole_multiple_of_estimate",
                 "small_value_not_confirmed", "far_from_estimate", "awards_cover_only_some_lots"]


def write_to_database(audit: pd.DataFrame) -> None:
    """Replace the table value_anomaly_audit. Nothing else in the database is changed."""
    table = audit[AUDIT_COLUMNS].rename(columns={"class": "audit_class"})
    connection = sqlite3.connect(DB_PATH)       # opened for writing (like anomalies.py): only this table is replaced
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript("DROP TABLE IF EXISTS value_anomaly_audit;" + AUDIT_TABLE_SQL)
        table.to_sql("value_anomaly_audit", connection, if_exists="append", index=False)
        connection.commit()
        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        n_rows = connection.execute("SELECT COUNT(*) FROM value_anomaly_audit").fetchone()[0]
    finally:
        connection.close()
    assert not violations, f"foreign key violations: {len(violations)}"
    assert n_rows == len(table), "row count differs after loading"
    print(f"Database: value_anomaly_audit {n_rows} rows, foreign key violations 0")


def count_table(frame: pd.DataFrame, column: str, labels: list) -> pd.DataFrame:
    """A table with a row per label and the numbers of high, low and all flagged tenders."""
    rows = []
    for label in labels:
        part = frame[frame[column] == label] if column == "class" else frame[frame[label]]
        rows.append({column if column == "class" else "sign": label, "high": int((part["direction"] == "high").sum()),
                     "low": int((part["direction"] == "low").sum()), "all": len(part)})
    return pd.DataFrame(rows)


def build_document(audit: pd.DataFrame) -> str:
    high, low = int((audit["direction"] == "high").sum()), int((audit["direction"] == "low").sum())
    classes = count_table(audit, "class", CLASSES)
    signs = count_table(audit, "sign", [c for c in audit.columns if c in (
        "other_currency_or_missing_amount", "database_value_differs_from_raw", "multi_award_different",
        "same_value_repeated_in_lot", "same_value_in_several_lots", "whole_multiple_of_estimate",
        "small_value_not_confirmed", "far_from_estimate", "awards_cover_only_some_lots")])
    remaining = audit[audit["class"] == "no_issue_found"]
    candidates = len(audit) - len(remaining)
    has_estimate = int(audit["estimate_eur"].notna().sum())
    only_some = audit[audit["awards_cover_only_some_lots"]]
    return f"""# Data-quality audit of the flagged contract values

_Generated by `src/audit_flagged.py`. Do not edit by hand: the file is overwritten on every run._

**What this is.** The {len(audit)} tenders flagged as statistically unusual ({high} unusually high, {low} unusually low;
`docs/anomalies/method_and_evaluation.md`) were looked up again in the **raw** csv files of their year (`awards.csv`,
`tender_lots.csv`, `main.csv`): only ids, amounts, currencies and lot ids were read, no titles and no names. Each tender
is sorted into one class by what its raw rows look like. **A class says that the rows show a pattern consistent with a
data problem. It does not say that there is one**, and "no issue found" does not say that the value is right.

## How the classes are decided

The first class that applies is used (the single signs are counted separately in the second table).

1. **currency_or_field_issue** - an award row in another currency than EUR or without an amount, or the contract value in
   the database differs from what the raw award rows give.
2. **multi_award_different** - a lot has several awards with different values (our rule takes the largest of them).
3. **repeated_or_summed_lots** - several awards of one lot carry the same value (a pattern consistent with one total value
   repeated for every supplier; it is counted once), or the same value appears in several lots, or the value is, within 1%,
   a whole multiple of the estimated value with as many lots awarded (a pattern consistent with a value that was repeated
   for each lot and then added up).
4. **units_candidate** - a value below {SMALL_VALUE_EUR:,} EUR that no estimated value confirms (the estimate is not
   within {CONFIRMS[0]}-{CONFIRMS[1]} times the value, or there is no estimate), or a value at least {FAR_FROM_ESTIMATE} times
   larger or smaller than the estimated value (a pattern consistent with a value entered in other units, for example
   thousands instead of euros).
5. **no_issue_found** - none of the above.

An estimated value exists for only {has_estimate} of the {len(audit)} flagged tenders, so for the others the
units check cannot be made against an estimate.

## Result: class by direction

{to_markdown_table(classes)}

**Without the tenders that have a data-quality candidate** (classes 1-4), **{len(remaining)} of {len(audit)} flagged tenders
remain** ({int((remaining['direction'] == 'high').sum())} high, {int((remaining['direction'] == 'low').sum())} low);
{candidates} ({int(((audit['direction'] == 'high') & (audit['class'] != 'no_issue_found')).sum())} high,
{int(((audit['direction'] == 'low') & (audit['class'] != 'no_issue_found')).sum())} low) show a pattern consistent with a
data problem.

## The single signs (a tender can have several)

{to_markdown_table(signs)}

`awards_cover_only_some_lots` is not used in the classes: it says that the tender has more lots than lots with an award row,
so its contract value covers only the awarded lots ({len(only_some)} of {len(audit)} flagged tenders). Lots can be
unawarded for ordinary reasons, but a value that covers only part of a tender is a pattern consistent with a lower value.

## Reading it

- Counts are small ({len(audit)} tenders), so shares are rough; a different threshold gives different tenders.
- A flagged tender in a class 1-4 is a place to check first, not a result. Without the check of an individual tender
  nothing here says that the value is wrong, or what a correct value would be.
- Tenders in class 5 are still not confirmed as real: the raw rows show nothing that points to a problem, but the checks
  are only the ones listed above.
- The per-tender rows (ids and numbers only) are in `docs/anomalies/flagged_audit.csv`.
"""


def main() -> None:
    flagged = load_flagged()
    print(f"Flagged tenders in the database: {len(flagged)} "
          f"(high {int((flagged['status'] == STATUS_HIGH).sum())}, low {int((flagged['status'] == STATUS_LOW).sum())})")
    rows = []
    for year, part in flagged.groupby("source_year"):
        rows += audit_year(int(year), part)
    audit = pd.DataFrame(rows)
    assert len(audit) == len(flagged) and audit["main_ocid"].is_unique, "a flagged tender was lost or doubled"
    print("Contract value in the database equals the raw award rows for:",
          f"{int((~audit['database_value_differs_from_raw']).sum())} of {len(audit)}")

    classes = count_table(audit, "class", CLASSES)
    print("\nClass by direction:\n" + classes.to_string(index=False))
    signs = [c for c in audit.columns if audit[c].dtype == bool]
    print("\nSigns (not exclusive):\n" + count_table(audit, "sign", signs).to_string(index=False))
    remaining = audit[audit["class"] == "no_issue_found"]
    print(f"\nRemaining without data-quality candidates: {len(remaining)} of {len(audit)} "
          f"(high {int((remaining['direction'] == 'high').sum())}, low {int((remaining['direction'] == 'low').sum())})")

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    audit.sort_values(["direction", "contract_value_eur"]).to_csv(DOCS_DIR / "flagged_audit.csv", index=False)
    (DOCS_DIR / "data_quality_audit.md").write_text(build_document(audit), encoding="utf-8")
    print(f"\nSaved: {DOCS_DIR / 'data_quality_audit.md'} and flagged_audit.csv")
    write_to_database(audit)


if __name__ == "__main__":
    main()
